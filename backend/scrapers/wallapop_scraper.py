"""
ResellingAgent - Wallapop Scraper
Scrapes product listings from Wallapop (Spain).
"""

import re
import json
import asyncio
from typing import List, Dict, Optional
from datetime import datetime
from urllib.parse import quote_plus, urljoin
from loguru import logger

from config.constants import (
    WALLAPOP_BASE_URL, MAX_PAGES_PER_SEARCH,
    ITEMS_PER_PAGE, MAX_IMAGES_TO_ANALYZE
)
from .base_scraper import BaseScraper, ScrapedItem
from .session_manager import SessionManager
from .proxy_manager import ProxyManager


class WallapopScraper(BaseScraper):
    """
    Scraper for Wallapop platform.
    Uses Playwright for browser automation with stealth mode.
    """
    
    PLATFORM_NAME = "wallapop"
    BASE_URL = WALLAPOP_BASE_URL
    
    # Wallapop specific selectors
    SELECTORS = {
        "item_card": '.ItemCardList, .ProductCard, [data-testid="product-card"]',
        "item_card_alt": 'a[href*="/app/product/"], .products-container a',
        "item_title": '.ItemCardList__title, .ProductCard__title, h3',
        "item_price": '.ItemCardList__price, .ProductCard__price, .ProductPrice',
        "item_image": '.ItemCardList__image img, .ProductCard__image img',
        "item_link": 'a[href*="/app/product/"]',
        "seller_name": '.UserProfile__name, [data-testid="seller-name"]',
        "seller_rating": '.UserProfile__rating, .star-rating',
        "search_results": '.ProductsContainer, .products-list, [data-testid="search-results"]',
        "load_more": '.load-more, button:has-text("Cargar más"), [data-testid="load-more"]',
        "no_results": '.no-results, .empty-state, [data-testid="no-results"]',
        "cookie_banner": '.cookie-banner, #cookies-policy',
        "login_modal": '.login-modal, [data-testid="login-modal"]',
    }
    
    def __init__(self, session_manager: SessionManager, proxy_manager: ProxyManager):
        super().__init__(session_manager, proxy_manager)
    
    def _get_domain(self) -> str:
        """Get Wallapop domain for cookies."""
        return ".wallapop.com"
    
    async def _accept_cookies(self):
        """Accept cookie banner if present."""
        try:
            # Wallapop uses various cookie consent mechanisms
            accept_selectors = [
                '#onetrust-accept-btn-handler',
                'button:has-text("Aceptar todo")',
                'button:has-text("Accept all")',
                '.cookie-accept-btn',
                '[data-testid="accept-cookies"]',
            ]
            for selector in accept_selectors:
                btn = await self.page.query_selector(selector)
                if btn:
                    await btn.click()
                    await self._random_delay(0.5, 1)
                    logger.debug("Cookie banner accepted")
                    return
        except Exception as e:
            logger.debug(f"No cookie banner found or error: {e}")
    
    async def _dismiss_popups(self):
        """Dismiss any popups."""
        try:
            close_selectors = [
                '.modal__close',
                '[data-testid="modal-close"]',
                'button[aria-label="Close"]',
                '.dialog-close',
                '.popup-close',
            ]
            for selector in close_selectors:
                btn = await self.page.query_selector(selector)
                if btn:
                    await btn.click()
                    await self._random_delay(0.5, 1)
                    logger.debug("Popup dismissed")
                    return
        except Exception as e:
            logger.debug(f"No popup found or error: {e}")
    
    async def _handle_popups(self):
        """Handle any popups that may appear."""
        await self._accept_cookies()
        await self._dismiss_popups()
    
    async def _parse_price(self, price_text: str) -> float:
        """Parse price text to float value."""
        if not price_text:
            return 0.0
        
        clean = price_text.strip()
        clean = re.sub(r'[€$\s]', '', clean)
        # Handle European number format
        clean = clean.replace('.', '').replace(',', '.')
        
        try:
            return float(clean)
        except ValueError:
            logger.warning(f"Could not parse price: '{price_text}'")
            return 0.0
    
    async def _extract_item_from_card(self, card_element) -> Optional[ScrapedItem]:
        """Extract item data from a search result card element."""
        try:
            # Get link and URL
            link_el = await card_element.query_selector('a[href*="/app/product/"]') or \
                      await card_element.query_selector('a[href]')
            if not link_el:
                return None
            
            href = await link_el.get_attribute('href')
            if not href:
                return None
            
            # Build full URL
            if href.startswith('/'):
                url = f"{self.BASE_URL}{href}"
            elif href.startswith('http'):
                url = href
            else:
                url = f"{self.BASE_URL}/{href}"
            
            # Extract item ID from URL
            external_id = ""
            id_match = re.search(r'/product/(\d+)', url)
            if id_match:
                external_id = id_match.group(1)
            
            # Get title
            title = ""
            title_el = await card_element.query_selector(
                '.ItemCardList__title, .ProductCard__title, h3, '
                '[data-testid="product-title"]'
            )
            if title_el:
                title = (await title_el.inner_text()).strip()
            if not title:
                title = (await link_el.get_attribute('title') or 
                        await link_el.get_attribute('aria-label') or "")
            
            # Get price
            price = 0.0
            price_el = await card_element.query_selector(
                '.ItemCardList__price, .ProductCard__price, .ProductPrice, '
                '[data-testid="product-price"]'
            )
            if price_el:
                price_text = await price_el.inner_text()
                price = await self._parse_price(price_text)
            
            # Get images
            image_urls = []
            img_elements = await card_element.query_selector_all(
                '.ItemCardList__image img, .ProductCard__image img, '
                'img[src*="wallapop.com"], img[data-src*="wallapop.com"]'
            )
            for img in img_elements[:MAX_IMAGES_TO_ANALYZE]:
                src = await img.get_attribute('src') or await img.get_attribute('data-src')
                if src and src not in image_urls:
                    image_urls.append(src)
            
            primary_image = image_urls[0] if image_urls else ""
            
            # Get location
            location = ""
            location_el = await card_element.query_selector(
                '.ItemCardList__location, .ProductCard__location, '
                '[data-testid="product-location"]'
            )
            if location_el:
                location = (await location_el.inner_text()).strip()
            
            # Skip if no title or price
            if not title or price <= 0:
                return None
            
            return ScrapedItem(
                url=url,
                platform="wallapop",
                external_id=external_id,
                title=title,
                description="",
                price=price,
                currency="EUR",
                image_urls=image_urls,
                primary_image_url=primary_image,
                num_photos=len(image_urls),
                location=location,
                country="es",
            )
            
        except Exception as e:
            logger.debug(f"Error extracting item from card: {e}")
            return None
    
    async def search(self, query: str, max_pages: int = None) -> List[ScrapedItem]:
        """
        Search Wallapop for items matching the query.
        Returns list of ScrapedItem objects.
        """
        max_pages = max_pages or MAX_PAGES_PER_SEARCH
        items = []
        
        # Get session
        session = self.session_manager.get_next_session()
        if not session:
            logger.error("No available session for Wallapop")
            return items
        
        # Create context
        self.context = await self._create_context(session)
        self.page = await self.context.new_page()
        
        try:
            for page_num in range(1, max_pages + 1):
                # Build search URL - Wallapop uses a different URL structure
                encoded_query = quote_plus(query)
                search_url = (
                    f"{self.BASE_URL}/app/search"
                    f"?filters=%7B%22keywords%22%3A%22{encoded_query}%22%7D"
                    f"&order=creation_date-des"
                    f"&page={page_num}"
                )
                
                logger.info(f"[Wallapop] Searching page {page_num}: {query}")
                
                # Navigate
                success = await self._safe_goto(search_url)
                if not success:
                    self.session_manager.mark_session_failure(session)
                    break
                
                # Handle popups
                await self._handle_popups()
                await self._random_delay(2, 3)
                
                # Check for no results
                no_results = await self.page.query_selector(self.SELECTORS["no_results"])
                if no_results:
                    logger.info(f"[Wallapop] No results for '{query}' on page {page_num}")
                    break
                
                # Wait for items to load
                items_loaded = await self._wait_for_selector(
                    f'{self.SELECTORS["item_card"]}, {self.SELECTORS["item_card_alt"]}',
                    timeout=15000
                )
                
                if not items_loaded:
                    await self._scroll_page(times=2)
                    await self._random_delay(1, 2)
                
                # Extract items from page
                card_elements = await self.page.query_selector_all(
                    f'{self.SELECTORS["item_card"]}, {self.SELECTORS["item_card_alt"]}'
                )
                
                if not card_elements:
                    logger.info(f"[Wallapop] No item cards found on page {page_num}")
                    break
                
                page_items = []
                for card in card_elements:
                    item = await self._extract_item_from_card(card)
                    if item:
                        page_items.append(item)
                
                items.extend(page_items)
                logger.info(f"[Wallapop] Page {page_num}: found {len(page_items)} items")
                
                # Check if there's a next page (load more or pagination)
                if page_num < max_pages:
                    load_more = await self.page.query_selector(self.SELECTORS["load_more"])
                    if load_more:
                        await load_more.click()
                        await self._random_delay(2, 3)
                    else:
                        # Check URL-based pagination
                        current_url = self.page.url
                        if f"page={page_num + 1}" not in current_url and page_num > 1:
                            logger.info(f"[Wallapop] No more pages for '{query}'")
                            break
                    await self._random_delay(2, 4)
            
            self.session_manager.mark_session_success(session)
            logger.info(f"[Wallapop] Total items for '{query}': {len(items)}")
            
        except Exception as e:
            logger.error(f"[Wallapop] Search error for '{query}': {e}")
            self.session_manager.mark_session_failure(session)
        finally:
            if self.page:
                await self.page.close()
            if self.context:
                await self.context.close()
            self.page = None
            self.context = None
        
        return items
    
    async def get_item_details(self, url: str) -> Optional[ScrapedItem]:
        """
        Get detailed information about a specific Wallapop listing.
        """
        session = self.session_manager.get_next_session()
        if not session:
            return None
        
        self.context = await self._create_context(session)
        self.page = await self.context.new_page()
        
        try:
            success = await self._safe_goto(url)
            if not success:
                self.session_manager.mark_session_failure(session)
                return None
            
            await self._handle_popups()
            await self._random_delay(1, 2)
            
            # Wait for content
            await self._wait_for_selector(
                '.ProductDetail, [data-testid="product-detail"], .item-detail',
                timeout=10000
            )
            
            # Extract details
            item_data = await self._extract_detail_page(url)
            
            if item_data:
                self.session_manager.mark_session_success(session)
            
            return item_data
            
        except Exception as e:
            logger.error(f"[Wallapop] Error getting details for {url}: {e}")
            self.session_manager.mark_session_failure(session)
            return None
        finally:
            if self.page:
                await self.page.close()
            if self.context:
                await self.context.close()
            self.page = None
            self.context = None
    
    async def _extract_detail_page(self, url: str) -> Optional[ScrapedItem]:
        """Extract detailed item data from item page."""
        try:
            # Title
            title = ""
            title_el = await self.page.query_selector(
                '.ProductDetail__title, [data-testid="product-title"], h1'
            )
            if title_el:
                title = (await title_el.inner_text()).strip()
            
            # Price
            price = 0.0
            price_el = await self.page.query_selector(
                '.ProductDetail__price, .ProductPrice, [data-testid="product-price"]'
            )
            if price_el:
                price_text = await price_el.inner_text()
                price = await self._parse_price(price_text)
            
            # Description
            description = ""
            desc_el = await self.page.query_selector(
                '.ProductDetail__description, [data-testid="product-description"], '
                '.item-description'
            )
            if desc_el:
                description = (await desc_el.inner_text()).strip()
            
            # Images
            image_urls = []
            img_elements = await self.page.query_selector_all(
                '.ProductDetail__gallery img, [data-testid="product-photos"] img, '
                '.carousel img, .gallery img'
            )
            for img in img_elements:
                src = await img.get_attribute('src') or await img.get_attribute('data-src')
                if src and ('wallapop.com' in src or 'cdn.wallapop.com' in src) and src not in image_urls:
                    image_urls.append(src)
            
            # Seller info
            seller_name = ""
            seller_rating = 0.0
            seller_num_sales = 0
            seller_url = ""
            
            seller_el = await self.page.query_selector(
                '.UserProfile__name, [data-testid="seller-name"], '
                'a[href*="/user/"]'
            )
            if seller_el:
                seller_name = (await seller_el.inner_text()).strip()
                seller_href = await seller_el.get_attribute('href')
                if seller_href:
                    seller_url = f"{self.BASE_URL}{seller_href}" if seller_href.startswith('/') else seller_href
            
            # Rating
            rating_el = await self.page.query_selector(
                '.UserProfile__rating-value, [data-testid="seller-rating"]'
            )
            if rating_el:
                try:
                    seller_rating = float((await rating_el.inner_text()).strip())
                except ValueError:
                    pass
            
            # Number of sales
            sales_el = await self.page.query_selector(
                '.UserProfile__sales-count, [data-testid="seller-sales"]'
            )
            if sales_el:
                sales_text = await sales_el.inner_text()
                sales_match = re.search(r'(\d+)', sales_text)
                if sales_match:
                    seller_num_sales = int(sales_match.group(1))
            
            # Location
            location = ""
            location_el = await self.page.query_selector(
                '.ProductDetail__location, [data-testid="product-location"]'
            )
            if location_el:
                location = (await location_el.inner_text()).strip()
            
            # Extract ID from URL
            external_id = ""
            id_match = re.search(r'/product/(\d+)', url)
            if id_match:
                external_id = id_match.group(1)
            
            return ScrapedItem(
                url=url,
                platform="wallapop",
                external_id=external_id,
                title=title,
                description=description,
                price=price,
                currency="EUR",
                image_urls=image_urls[:MAX_IMAGES_TO_ANALYZE],
                primary_image_url=image_urls[0] if image_urls else "",
                seller_name=seller_name,
                seller_rating=seller_rating,
                seller_num_sales=seller_num_sales,
                seller_url=seller_url,
                location=location,
                country="es",
                num_photos=len(image_urls),
            )
            
        except Exception as e:
            logger.error(f"[Wallapop] Error extracting detail page: {e}")
            return None
    
    async def check_item_status(self, url: str) -> Dict:
        """
        Check if a Wallapop item is still available and current price.
        """
        result = {
            "available": False,
            "price": 0.0,
            "status": "unknown",
            "title": "",
        }
        
        session = self.session_manager.get_next_session()
        if not session:
            return result
        
        self.context = await self._create_context(session)
        self.page = await self.context.new_page()
        
        try:
            success = await self._safe_goto(url)
            if not success:
                result["status"] = "error"
                return result
            
            await self._handle_popups()
            await self._random_delay(1, 2)
            
            # Check if item is sold/removed
            page_content = await self.page.content()
            
            if "este artículo ya no está disponible" in page_content.lower() or \
               "this product is no longer available" in page_content.lower() or \
               "artículo vendido" in page_content.lower():
                result["status"] = "sold"
                result["available"] = False
            elif "este artículo ha sido eliminado" in page_content.lower() or \
                 "not found" in page_content.lower() or \
                 "página no encontrada" in page_content.lower():
                result["status"] = "removed"
                result["available"] = False
            else:
                # Item is available - get current price
                price_el = await self.page.query_selector(
                    '.ProductDetail__price, .ProductPrice, [data-testid="product-price"]'
                )
                if price_el:
                    price_text = await price_el.inner_text()
                    result["price"] = await self._parse_price(price_text)
                
                result["available"] = True
                result["status"] = "active"
                
                # Get title
                title_el = await self.page.query_selector(
                    '.ProductDetail__title, [data-testid="product-title"], h1'
                )
                if title_el:
                    result["title"] = (await title_el.inner_text()).strip()
            
            self.session_manager.mark_session_success(session)
            
        except Exception as e:
            logger.error(f"[Wallapop] Error checking status for {url}: {e}")
            result["status"] = "error"
            self.session_manager.mark_session_failure(session)
        finally:
            if self.page:
                await self.page.close()
            if self.context:
                await self.context.close()
            self.page = None
            self.context = None
        
        return result
