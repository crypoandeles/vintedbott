"""
ResellingAgent - Proxy Manager
Handles proxy rotation to avoid IP-based blocking.
"""

import random
from typing import Optional, List, Dict
from dataclasses import dataclass
from datetime import datetime, timedelta
from loguru import logger
from config.settings import settings


@dataclass
class Proxy:
    """Represents a proxy server."""
    host: str
    port: int
    username: Optional[str] = None
    password: Optional[str] = None
    country: Optional[str] = None
    is_active: bool = True
    consecutive_failures: int = 0
    last_used: Optional[datetime] = None
    total_requests: int = 0
    successful_requests: int = 0
    
    @property
    def url(self) -> str:
        """Get proxy URL for Playwright."""
        if self.username and self.password:
            return f"http://{self.username}:{self.password}@{self.host}:{self.port}"
        return f"http://{self.host}:{self.port}"
    
    @property
    def server(self) -> str:
        """Get proxy server address."""
        return f"http://{self.host}:{self.port}"
    
    def mark_used(self):
        self.last_used = datetime.now()
        self.total_requests += 1
    
    def mark_success(self):
        self.successful_requests += 1
        self.consecutive_failures = 0
    
    def mark_failure(self):
        self.consecutive_failures += 1
        if self.consecutive_failures >= 3:
            self.is_active = False
            logger.warning(f"Proxy {self.host}:{self.port} deactivated after 3 failures")
    
    def reactivate(self):
        """Reactivate a deactivated proxy."""
        self.is_active = True
        self.consecutive_failures = 0


class ProxyManager:
    """
    Manages proxy rotation for scraping.
    Supports multiple proxy providers and automatic rotation.
    """
    
    def __init__(self):
        self.proxies: List[Proxy] = []
        self.current_index = 0
        self.use_proxies = settings.proxy_enabled
        
        if self.use_proxies:
            logger.info("Proxy manager initialized with proxy support enabled")
        else:
            logger.info("Proxy manager initialized in direct mode (no proxies)")
    
    def add_proxy(self, host: str, port: int, username: str = None, 
                  password: str = None, country: str = None) -> Proxy:
        """Add a proxy to the pool."""
        proxy = Proxy(
            host=host,
            port=port,
            username=username,
            password=password,
            country=country
        )
        self.proxies.append(proxy)
        logger.info(f"Proxy added: {host}:{port} ({country or 'unknown'})")
        return proxy
    
    def add_proxies_from_list(self, proxy_list: List[Dict]):
        """Add multiple proxies from a list of dicts."""
        for proxy_data in proxy_list:
            self.add_proxy(
                host=proxy_data.get("host"),
                port=proxy_data.get("port"),
                username=proxy_data.get("username"),
                password=proxy_data.get("password"),
                country=proxy_data.get("country")
            )
    
    def get_next_proxy(self, country: str = None) -> Optional[Proxy]:
        """
        Get the next available proxy.
        If country specified, prefer proxies from that country.
        """
        if not self.use_proxies or not self.proxies:
            return None
        
        # Filter active proxies
        active = [p for p in self.proxies if p.is_active]
        
        if not active:
            # All proxies inactive - reactivate them
            logger.warning("All proxies inactive, reactivating...")
            for proxy in self.proxies:
                proxy.reactivate()
            active = self.proxies
        
        # Prefer specific country if requested
        if country:
            country_proxies = [p for p in active if p.country == country]
            if country_proxies:
                active = country_proxies
        
        # Round-robin selection
        proxy = active[self.current_index % len(active)]
        self.current_index += 1
        proxy.mark_used()
        
        return proxy
    
    def get_random_proxy(self, country: str = None) -> Optional[Proxy]:
        """Get a random available proxy."""
        if not self.use_proxies or not self.proxies:
            return None
        
        active = [p for p in self.proxies if p.is_active]
        if not active:
            for proxy in self.proxies:
                proxy.reactivate()
            active = self.proxies
        
        if country:
            country_proxies = [p for p in active if p.country == country]
            if country_proxies:
                active = country_proxies
        
        if not active:
            return None
        
        proxy = random.choice(active)
        proxy.mark_used()
        return proxy
    
    def mark_success(self, proxy: Proxy):
        """Mark a proxy request as successful."""
        if proxy:
            proxy.mark_success()
    
    def mark_failure(self, proxy: Proxy):
        """Mark a proxy request as failed."""
        if proxy:
            proxy.mark_failure()
    
    def get_playwright_proxy_config(self, proxy: Proxy = None) -> Optional[Dict]:
        """
        Get proxy configuration for Playwright browser.
        """
        if not proxy:
            proxy = self.get_next_proxy()
        
        if not proxy:
            return None
        
        config = {"server": proxy.server}
        if proxy.username and proxy.password:
            config["username"] = proxy.username
            config["password"] = proxy.password
        
        return config
    
    def get_proxy_status(self) -> List[Dict]:
        """Get status of all proxies."""
        return [
            {
                "host": p.host,
                "port": p.port,
                "country": p.country,
                "is_active": p.is_active,
                "consecutive_failures": p.consecutive_failures,
                "total_requests": p.total_requests,
                "success_rate": f"{p.successful_requests / max(p.total_requests, 1):.2%}",
                "last_used": p.last_used.isoformat() if p.last_used else None,
            }
            for p in self.proxies
        ]
    
    @property
    def active_count(self) -> int:
        return len([p for p in self.proxies if p.is_active])
    
    @property
    def total_count(self) -> int:
        return len(self.proxies)
