"""
ResellingAgent - Base Scraper
Abstract base class for all platform scrapers.
"""

import asyncio
import random
import time
from abc import ABC, abstractmethod
from typing import List, Dict, Optional, AsyncGenerator
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger
from playwright.async_api import async_playwright, Browser, BrowserContext, Page

from config.settings import settings
from config.constants import (
    REQUEST_DELAY_MIN, REQUEST_DELAY_MAX, 
    PAGE_LOAD_TIMEOUT, SCROLL_PAUSE_TIME,
    MAX_PAGES_PER_SEARCH, ITEMS_PER_PAGE
)
from .session_manager import SessionManager, AccountSession
from .proxy_manager import ProxyManager, Proxy


@dataclass
class ScrapedItem:
    """Represents a single item scraped from a platform."""
    url: str
    platform: str
    external_id: str
    title: str
    description: str
    price: float
    currency: str = "EUR"
    image_urls: List[str] = field(default_factory=list)
    primary_image_url: str = ""
    seller_name: str = ""
    seller_rating: float = 0.0
    seller_num_sales: int = 0
    seller_account_age_days: int = 0
    seller_url: str = ""
    location: str = ""
    country: str = ""
    num_photos: int = 0
    num_likes: int = 0
    category: str = ""
    raw_data: Dict = field(default_factory=dict)
    
    @property
    def has_minimum_photos(self) -> bool:
        return self.num_photos >= 2
    
    def to_dict(self) -> Dict:
        return {
            "url": self.url,
            "platform": self.platform,
            "external_id": self.external_id,
            "title": self.title,
            "description": self.description,
            "price": self.price,
            "currency": self.currency,
            "image_urls": self.image_urls,
            "primary_image_url": self.primary_image_url,
            "seller_name": self.seller_name,
            "seller_rating": self.seller_rating,
            "seller_num_sales": self.seller_num_sales,
            "seller_account_age_days": self.seller_account_age_days,
            "seller_url": self.seller_url,
            "location": self.location,
            "country": self.country,
            "num_photos": self.num_photos,
            "num_likes": self.num_likes,
            "category": self.category,
        }


class BaseScraper(ABC):
    """
    Abstract base scraper with common functionality.
    All platform-specific scrapers must inherit from this.
    """
    
    PLATFORM_NAME: str = "base"
    BASE_URL: str = ""
    
    def __init__(self, session_manager: SessionManager, proxy_manager: ProxyManager):
        self.session_manager = session_manager
        self.proxy_manager = proxy_manager
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self._playwright = None
        self._is_running = False
    
    async def start(self):
        """Initialize browser and resources."""
        logger.info(f"Starting {self.PLATFORM_NAME} scraper...")
        self._playwright = await async_playwright().start()
        
        # Get proxy config
        proxy_config = self.proxy_manager.get_playwright_proxy_config()
        
        # Launch browser
        launch_args = {
            "headless": True,
            "args": [
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-accelerated-2d-canvas",
                "--no-first-run",
                "--no-zygote",
                "--disable-gpu",
            ]
        }
        if proxy_config:
            launch_args["proxy"] = proxy_config
        
        self.browser = await self._playwright.chromium.launch(**launch_args)
        self._is_running = True
        logger.info(f"{self.PLATFORM_NAME} scraper started successfully")
    
    async def stop(self):
        """Clean up browser and resources."""
        logger.info(f"Stopping {self.PLATFORM_NAME} scraper...")
        self._is_running = False
        
        if self.context:
            await self.context.close()
        if self.browser:
            await self.browser.close()
        if self._playwright:
            await self._playwright.stop()
        
        logger.info(f"{self.PLATFORM_NAME} scraper stopped")
    
    async def _create_context(self, session: AccountSession = None) -> BrowserContext:
        """Create a new browser context with optional session cookies."""
        context_options = {
            "viewport": {"width": 1920, "height": 1080},
            "user_agent": self._get_user_agent(),
            "locale": "es-ES",
            "timezone_id": "Europe/Madrid",
        }
        
        context = await self.browser.new_context(**context_options)
        
        # Add cookies if session is logged in
        if session and session.cookies:
            cookies = []
            for name, value in session.cookies.items():
                cookies.append({
                    "name": name,
                    "value": value,
                    "domain": self._get_domain(),
                    "path": "/",
                })
            await context.add_cookies(cookies)
        
        # Stealth scripts
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
            Object.defineProperty(navigator, 'languages', { get: () => ['es-ES', 'es', 'en'] });
            window.chrome = { runtime: {} };
        """)
        
        return context
    
    def _get_user_agent(self) -> str:
        """Get a realistic user agent string."""
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        ]
        return random.choice(user_agents)
    
    @abstractmethod
    def _get_domain(self) -> str:
        """Get the domain for cookies."""
        pass
    
    async def _random_delay(self, min_seconds: float = None, max_seconds: float = None):
        """Add a random delay between actions to appear human."""
        min_s = min_seconds or REQUEST_DELAY_MIN
        max_s = max_seconds or REQUEST_DELAY_MAX
        delay = random.uniform(min_s, max_s)
        await asyncio.sleep(delay)
    
    async def _safe_goto(self, url: str, timeout: int = None) -> bool:
        """Safely navigate to a URL with error handling."""
        timeout = timeout or PAGE_LOAD_TIMEOUT
        try:
            await self.page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await self._random_delay(1, 2)
            return True
        except Exception as e:
            logger.error(f"Navigation failed for {url}: {e}")
            return False
    
    async def _scroll_page(self, times: int = 3):
        """Scroll the page to load more content."""
        for i in range(times):
            await self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(SCROLL_PAUSE_TIME)
    
    async def _wait_for_selector(self, selector: str, timeout: int = 10000) -> bool:
        """Wait for a selector to appear on the page."""
        try:
            await self.page.wait_for_selector(selector, timeout=timeout)
            return True
        except Exception:
            return False
    
    @abstractmethod
    async def search(self, query: str, max_pages: int = None) -> List[ScrapedItem]:
        """
        Search for items matching the query.
        Must be implemented by subclasses.
        """
        pass
    
    @abstractmethod
    async def get_item_details(self, url: str) -> Optional[ScrapedItem]:
        """
        Get detailed information about a specific item.
        Must be implemented by subclasses.
        """
        pass
    
    @abstractmethod
    async def check_item_status(self, url: str) -> Dict:
        """
        Check if an item is still available and if price changed.
        Returns: {"available": bool, "price": float, "status": str}
        """
        pass
    
    async def search_multiple(self, queries: List[str], max_pages: int = None) -> List[ScrapedItem]:
        """
        Search for multiple queries and return combined results.
        Removes duplicates based on URL.
        """
        all_items = []
        seen_urls = set()
        
        for query in queries:
            logger.info(f"[{self.PLATFORM_NAME}] Searching: '{query}'")
            try:
                items = await self.search(query, max_pages=max_pages)
                for item in items:
                    if item.url not in seen_urls:
                        seen_urls.add(item.url)
                        all_items.append(item)
                
                await self._random_delay(2, 4)
            except Exception as e:
                logger.error(f"[{self.PLATFORM_NAME}] Search failed for '{query}': {e}")
                continue
        
        logger.info(f"[{self.PLATFORM_NAME}] Total unique items found: {len(all_items)}")
        return all_items
    
    @property
    def is_running(self) -> bool:
        return self._is_running
