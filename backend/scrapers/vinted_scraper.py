"""
ResellingAgent - Vinted Scraper
Scrapes product listings from Vinted (Spain and Europe).
"""

import re
import json
import asyncio
from typing import List, Dict, Optional
from datetime import datetime
from urllib.parse import quote_plus, urljoin
from loguru import logger
from bs4 import BeautifulSoup

from config.constants import (
    VINTED_BASE_URL, VINTED_BASE_URL_EU, MAX_PAGES_PER_SEARCH,
    ITEMS_PER_PAGE, MAX_IMAGES_TO_ANALYZE
)
from .base_scraper import BaseScraper, ScrapedItem
from .session_manager import SessionManager
from .proxy_manager import ProxyManager


class VintedScraper(BaseScraper):
    """
    Scraper for Vinted platform.
    Uses Playwright for browser automation with stealth mode.
    """
    
    PLATFORM_NAME = "vinted"
    BASE_URL = VINTED_BASE_URL
    
    # Vinted specific selectors
    SELECTORS = {
        "item_card": '[data-testid="listing-item"]',
        "item_card_alt": '.catalog-item, .new-item-box__container, a[href*="/catalog/"]',
        "item_title": '[data-testid="listing-title"], .item-box__title, h2',
        "item_price": '[data-testid="listing-price"], .item-box__price--main-price, .item-box__price',
        "item_image": 'img[src*="images.vinted.fr"], img[data-src*="images.vinted.fr"]',
        "item_link": 'a[href*="/catalog/"]',
        "seller_name": '[data-testid="user-name"], .user-info__username',
        "seller_rating": '.star-rating, [data-testid="user-rating"]',
        "search_results": '[data-testid="search-results"], .catalog-grid, .feed-grid',
        "pagination_next": 'a[rel="next"], .pagination__next',
        "no_results": '.no-results, [data-testid="no-results"]',
        "login_modal": '.modal--login, [data-testid="login-modal"]',
        "cookie_banner": '.web-ui--cookie-notice, #onetrust-banner-sdk',
    }
    
    def __init__(self, session_manager: SessionManager, proxy_manager: ProxyManager, 
                 country: str = "es"):
        super().__init__(session_manager, proxy_manager)
        self.country = country
        self.base_url = VINTED_BASE_URL_EU.get(country, VINTED_BASE_URL)
    
    def _get_domain(self) -> str:
        """Get Vinted domain for cookies."""
        domain_map = {
            "es": ".vinted.es",
            "fr": ".vinted.fr",
            "de": ".vinted.de",
            "it": ".vinted.it",
            "nl": ".vinted.nl",
            "pt": ".vinted.pt",
            "cz": ".vinted.cz",
        }
        return domain_map.get(self.country, ".vinted.es")
    
    async def _accept_cookies(self):
        """Accept cookie banner if present."""
        try:
            cookie_btn = await self.page.query_selector(
                '#onetrust-accept-btn-handler, [data-testid="cookie-accept"], '
                'button:has-text("Aceptar"), button:has-text("Accept")'
            )
            if cookie_btn:
                await cookie_btn.click()
                await self._random_delay(0.5, 1)
                logger.debug("Cookie banner accepted")
        except Exception as e:
            logger.debug(f"No cookie banner found or error: {e}")
    
    async def _dismiss_login_modal(self):
        """Close login modal if it appears."""
        try:
            close_btn = await self.page.query_selector(
                '.modal__close, [data-testid="modal-close"], '
                'button[aria-label="Close"], .dialog-close'
            )
            if close_btn:
                await close_btn.click()
                await self._random_delay(0.5, 1)
                logger.debug("Login modal dismissed")
        except Exception as e:
            logger.debug(f"No login modal found or error: {e}")
    
    async def _handle_popups(self):
        """Handle any popups that may appear."""
        await self._accept_cookies()
        await self._dismiss_login_modal()
    
    async def _parse_price(self, price_text: str) -> float:
        """Parse price text to float value."""
        if not price_text:
            return 0.0
        
        # Remove currency symbols and whitespace
        clean = price_text.strip()
        clean = re.sub(r'[€$£\s]', '', clean)
        # Handle European number format (1.234,56 -> 1234.56)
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
            link_el = await card_element.query_selector('a[href*="/catalog/"]') or \
                      await card_element.query_selector('a[href]')
            if not link_el:
                return None
            
            href = await link_el.get_attribute('href')
            if not href:
                return None
            
            # Build full URL
            if href.startswith('/'):
                url = f"{self.base_url}{href}"
            elif href.startswith('http'):
                url = href
            else:
                url = f"{self.base_url}/{href}"
            
            # Extract item ID from URL
            external_id = ""
            id_match = re.search(r'/(\d+)-', url)
            if id_match:
                external_id = id_match.group(1)
            else:
                id_match = re.search(r'catalog/(\d+)', url)
                if id_match:
                    external_id = id_match.group(1)
            
            # Get title
            title = ""
            title_el = await card_element.query_selector(
                '[data-testid="listing-title"], .item-box__title, '
                'h2, h3, .new-item-box__title, p.item-box__title'
            )
            if title_el:
                title = (await title_el.inner_text()).strip()
            if not title:
                title = (await link_el.get_attribute('title') or 
                        await link_el.get_attribute('aria-label') or "")
            
            # Get price
            price = 0.0
            price_el = await card_element.query_selector(
                '[data-testid="listing-price"], .item-box__price--main-price, '
                '.item-box__price, .new-item-box__price'
            )
            if price_el:
                price_text = await price_el.inner_text()
                price = await self._parse_price(price_text)
            
            # Get images
            image_urls = []
            img_elements = await card_element.query_selector_all(
                'img[src*="images.vinted.fr"], img[data-src*="images.vinted.fr"]'
            )
            for img in img_elements[:MAX_IMAGES_TO_ANALYZE]:
                src = await img.get_attribute('src') or await img.get_attribute('data-src')
                if src and src not in image_urls:
                    image_urls.append(src)
            
            primary_image = image_urls[0] if image_urls else ""
            
            # Skip if no title or price
            if not title or price <= 0:
                return None
            
            return ScrapedItem(
                url=url,
                platform="vinted",
                external_id=external_id,
                title=title,
                description="",  # Will be filled in detail view
                price=price,
                currency="EUR",
                image_urls=image_urls,
                primary_image_url=primary_image,
                num_photos=len(image_urls),
                country=self.country,
            )
            
        except Exception as e:
            logger.debug(f"Error extracting item from card: {e}")
            return None
    
    async def search(self, query: str, max_pages: int = None) -> List[ScrapedItem]:
        """
        Search Vinted for items matching the query.
        Returns list of ScrapedItem objects.
        """
        max_pages = max_pages or MAX_PAGES_PER_SEARCH
        items = []
        
        # Get session
        session = self.session_manager.get_next_session()
        if not session:
            logger.error("No available session for Vinted")
            return items
        
        # Create context
        self.context = await self._create_context(session)
        self.page = await self.context.new_page()
        
        try:
            for page_num in range(1, max_pages + 1):
                # Build search URL
                encoded_query = quote_plus(query)
                search_url = f"{self.base_url}/catalog?search_text={encoded_query}&order=newest_first&page={page_num}"
                
                logger.info(f"[Vinted] Searching page {page_num}: {query}")
                
                # Navigate
                success = await self._safe_goto(search_url)
                if not success:
                    self.session_manager.mark_session_failure(session)
                    break
                
                # Handle popups
                await self._handle_popups()
                await self._random_delay(1, 2)
                
                # Check for no results
                no_results = await self.page.query_selector(self.SELECTORS["no_results"])
                if no_results:
                    logger.info(f"[Vinted] No results for '{query}' on page {page_num}")
                    break
                
                # Wait for items to load
                items_loaded = await self._wait_for_selector(
                    f'{self.SELECTORS["item_card"]}, {self.SELECTORS["item_card_alt"]}',
                    timeout=15000
                )
                
                if not items_loaded:
                    # Try scrolling to trigger lazy loading
                    await self._scroll_page(times=2)
                    await self._random_delay(1, 2)
                
                # Extract items from page
                card_elements = await self.page.query_selector_all(
                    f'{self.SELECTORS["item_card"]}, {self.SELECTORS["item_card_alt"]}'
                )
                
                if not card_elements:
                    logger.info(f"[Vinted] No item cards found on page {page_num}")
                    break
                
                page_items = []
                for card in card_elements:
                    item = await self._extract_item_from_card(card)
                    if item:
                        page_items.append(item)
                
                items.extend(page_items)
                logger.info(f"[Vinted] Page {page_num}: found {len(page_items)} items")
                
                # Check if there's a next page
                if page_num < max_pages:
                    next_btn = await self.page.query_selector(self.SELECTORS["pagination_next"])
                    if not next_btn:
                        logger.info(f"[Vinted] No more pages for '{query}'")
                        break
                    await self._random_delay(2, 4)
            
            self.session_manager.mark_session_success(session)
            logger.info(f"[Vinted] Total items for '{query}': {len(items)}")
            
        except Exception as e:
            logger.error(f"[Vinted] Search error for '{query}': {e}")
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
        Get detailed information about a specific Vinted listing.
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
            await self._wait_for_selector('.item-box, [data-testid="listing-detail"]', timeout=10000)
            
            # Extract details
            item_data = await self._extract_detail_page(url)
            
            if item_data:
                self.session_manager.mark_session_success(session)
            
            return item_data
            
        except Exception as e:
            logger.error(f"[Vinted] Error getting details for {url}: {e}")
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
                '[data-testid="listing-title"], .item-box__title h1, h1'
            )
            if title_el:
                title = (await title_el.inner_text()).strip()
            
            # Price
            price = 0.0
            price_el = await self.page.query_selector(
                '[data-testid="listing-price"], .item-box__price--main-price'
            )
            if price_el:
                price_text = await price_el.inner_text()
                price = await self._parse_price(price_text)
            
            # Description
            description = ""
            desc_el = await self.page.query_selector(
                '[data-testid="listing-description"], .item-box__description, '
                '.item-description, [data-testid="item-description"]'
            )
            if desc_el:
                description = (await desc_el.inner_text()).strip()
            
            # Images
            image_urls = []
            img_elements = await self.page.query_selector_all(
                '.item-photos img, [data-testid="listing-photos"] img, '
                'img[src*="images.vinted.fr"]'
            )
            for img in img_elements:
                src = await img.get_attribute('src') or await img.get_attribute('data-src')
                if src and 'images.vinted.fr' in src and src not in image_urls:
                    # Get high-res version
                    high_res = src.replace('/format:thumbnail/', '/format:hd/')
                    image_urls.append(high_res)
            
            # Seller info
            seller_name = ""
            seller_rating = 0.0
            seller_num_sales = 0
            seller_url = ""
            
            seller_el = await self.page.query_selector(
                '[data-testid="user-name"], .user-info__username, '
                'a[href*="/members/"]'
            )
            if seller_el:
                seller_name = (await seller_el.inner_text()).strip()
                seller_href = await seller_el.get_attribute('href')
                if seller_href:
                    seller_url = f"{self.base_url}{seller_href}" if seller_href.startswith('/') else seller_href
            
            # Try to get seller rating
            rating_el = await self.page.query_selector(
                '.star-rating__value, [data-testid="user-rating-value"]'
            )
            if rating_el:
                try:
                    seller_rating = float((await rating_el.inner_text()).strip())
                except ValueError:
                    pass
            
            # Number of sales
            sales_el = await self.page.query_selector(
                '[data-testid="user-sales-count"], .user-info__sales'
            )
            if sales_el:
                sales_text = await sales_el.inner_text()
                sales_match = re.search(r'(\d+)', sales_text)
                if sales_match:
                    seller_num_sales = int(sales_match.group(1))
            
            # Location
            location = ""
            location_el = await self.page.query_selector(
                '[data-testid="listing-location"], .item-box__location'
            )
            if location_el:
                location = (await location_el.inner_text()).strip()
            
            # Extract ID from URL
            external_id = ""
            id_match = re.search(r'/(\d+)-', url)
            if id_match:
                external_id = id_match.group(1)
            
            return ScrapedItem(
                url=url,
                platform="vinted",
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
                country=self.country,
                num_photos=len(image_urls),
            )
            
        except Exception as e:
            logger.error(f"[Vinted] Error extracting detail page: {e}")
            return None
    
    async def check_item_status(self, url: str) -> Dict:
        """
        Check if a Vinted item is still available and current price.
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
            
            if "Este artículo ya no está disponible" in page_content or \
               "This item is no longer available" in page_content or \
               "Cet article n'est plus disponible" in page_content:
                result["status"] = "sold"
                result["available"] = False
            elif "artículo ha sido eliminado" in page_content or \
                 "has been removed" in page_content:
                result["status"] = "removed"
                result["available"] = False
            else:
                # Item is available - get current price
                price_el = await self.page.query_selector(
                    '[data-testid="listing-price"], .item-box__price--main-price'
                )
                if price_el:
                    price_text = await price_el.inner_text()
                    result["price"] = await self._parse_price(price_text)
                
                result["available"] = True
                result["status"] = "active"
                
                # Get title
                title_el = await self.page.query_selector(
                    '[data-testid="listing-title"], .item-box__title h1, h1'
                )
                if title_el:
                    result["title"] = (await title_el.inner_text()).strip()
            
            self.session_manager.mark_session_success(session)
            
        except Exception as e:
            logger.error(f"[Vinted] Error checking status for {url}: {e}")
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
