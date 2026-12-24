"""
ResellingAgent - Main Orchestrator
Central pipeline that connects scraping, analysis, scoring, and notifications.
"""

import asyncio
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from loguru import logger
from sqlalchemy import select, and_, or_, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import settings
from config.categories import (
    get_products_by_demand, get_all_enabled_products,
    Category, DemandLevel, Product
)
from config.constants import SCORE_MIN_NOTIFY, SCORE_AUTO_BUY
from database.connection import AsyncSessionLocal
from database.models import (
    ScrapedListing, Opportunity, MonitoredProduct,
    MarketPrice, ScrapeLog, ListingStatus, OpportunityStatus, Platform
)
from scrapers import VintedScraper, WallapopScraper, SessionManager, ProxyManager, ScrapedItem
from analyzers import gemini_analyzer
from scoring import scorer
from notifications import telegram_notifier


class Orchestrator:
    """
    Main orchestrator that coordinates all system components:
    1. Scraping - Find new listings
    2. Analysis - Identify products and estimate prices
    3. Scoring - Calculate opportunity scores
    4. Notification - Alert user about opportunities
    5. Auto-purchase - Execute purchases when criteria met
    """
    
    def __init__(self):
        self.vinted_scraper: Optional[VintedScraper] = None
        self.wallapop_scraper: Optional[WallapopScraper] = None
        self.proxy_manager = ProxyManager()
        self._is_initialized = False
    
    async def initialize(self):
        """Initialize all components."""
        logger.info("Initializing Orchestrator...")
        
        # Initialize session managers
        vinted_accounts = settings.get_vinted_accounts()
        wallapop_accounts = settings.get_wallapop_accounts()
        
        vinted_session_mgr = SessionManager("vinted", vinted_accounts)
        wallapop_session_mgr = SessionManager("wallapop", wallapop_accounts)
        
        # Initialize scrapers
        self.vinted_scraper = VintedScraper(vinted_session_mgr, self.proxy_manager, country="es")
        self.wallapop_scraper = WallapopScraper(wallapop_session_mgr, self.proxy_manager)
        
        # Initialize Telegram
        await telegram_notifier.initialize()
        
        self._is_initialized = True
        logger.info("Orchestrator initialized successfully")
    
    async def start_scrapers(self):
        """Start browser instances for scrapers."""
        if self.vinted_scraper:
            await self.vinted_scraper.start()
        if self.wallapop_scraper:
            await self.wallapop_scraper.start()
    
    async def stop_scrapers(self):
        """Stop browser instances."""
        if self.vinted_scraper:
            await self.vinted_scraper.stop()
        if self.wallapop_scraper:
            await self.wallapop_scraper.stop()
    
    # ==========================================
    # SCRAPING PIPELINE
    # ==========================================
    
    async def run_scraping_cycle(self, demand_level: str = "high"):
        """
        Execute a full scraping cycle for products of given demand level.
        Called by scheduler at appropriate intervals.
        """
        if not self._is_initialized:
            await self.initialize()
        
        start_time = datetime.now()
        logger.info(f"Starting scraping cycle for demand level: {demand_level}")
        
        # Get products to search for
        demand_enum = DemandLevel(demand_level)
        products = get_products_by_demand(demand_enum)
        
        if not products:
            logger.warning(f"No products found for demand level: {demand_level}")
            return
        
        # Collect all search queries
        all_queries = []
        for product in products:
            all_queries.extend(product.get_search_queries())
        
        # Scrape Vinted
        vinted_items = []
        if self.vinted_scraper and self.vinted_scraper.is_running:
            try:
                vinted_items = await self.vinted_scraper.search_multiple(all_queries, max_pages=3)
            except Exception as e:
                logger.error(f"Vinted scraping failed: {e}")
        
        # Scrape Wallapop
        wallapop_items = []
        if self.wallapop_scraper and self.wallapop_scraper.is_running:
            try:
                wallapop_items = await self.wallapop_scraper.search_multiple(all_queries, max_pages=3)
            except Exception as e:
                logger.error(f"Wallapop scraping failed: {e}")
        
        # Save to database
        all_items = vinted_items + wallapop_items
        new_count, updated_count = await self._save_scraped_items(all_items)
        
        # Log the scraping cycle
        duration = (datetime.now() - start_time).total_seconds()
        await self._log_scrape_cycle(
            platform="all",
            items_found=len(all_items),
            items_new=new_count,
            items_updated=updated_count,
            duration_seconds=duration,
            search_query=f"demand:{demand_level}"
        )
        
        logger.info(
            f"Scraping cycle complete: {len(all_items)} items found, "
            f"{new_count} new, {updated_count} updated in {duration:.1f}s"
        )
    
    async def _save_scraped_items(self, items: List[ScrapedItem]) -> tuple:
        """Save scraped items to database, tracking new vs updated."""
        new_count = 0
        updated_count = 0
        
        async with AsyncSessionLocal() as session:
            for item in items:
                # Check if listing already exists
                result = await session.execute(
                    select(ScrapedListing).where(ScrapedListing.url == item.url)
                )
                existing = result.scalar_one_or_none()
                
                if existing:
                    # Update if price changed
                    if existing.price != item.price:
                        existing.price = item.price
                        existing.price_changed_at = datetime.now()
                        existing.last_seen_at = datetime.now()
                        existing.last_analyzed_at = None  # Mark for re-analysis
                        updated_count += 1
                    else:
                        existing.last_seen_at = datetime.now()
                else:
                    # Create new listing
                    listing = ScrapedListing(
                        url=item.url,
                        platform=Platform(item.platform),
                        external_id=item.external_id,
                        title=item.title,
                        description=item.description,
                        price=item.price,
                        currency=item.currency,
                        image_urls=item.image_urls,
                        primary_image_url=item.primary_image_url,
                        seller_name=item.seller_name,
                        seller_rating=item.seller_rating,
                        seller_num_sales=item.seller_num_sales,
                        seller_account_age_days=item.seller_account_age_days,
                        seller_url=item.seller_url,
                        location=item.location,
                        country=item.country,
                        num_photos=item.num_photos,
                        num_likes=item.num_likes,
                        status=ListingStatus.ACTIVE,
                    )
                    session.add(listing)
                    new_count += 1
            
            await session.commit()
        
        return new_count, updated_count
    
    # ==========================================
    # ANALYSIS PIPELINE
    # ==========================================
    
    async def run_analysis_cycle(self):
        """
        Analyze new/unanalyzed listings using Gemini.
        Called by scheduler every 5 minutes.
        """
        logger.info("Starting analysis cycle...")
        
        async with AsyncSessionLocal() as session:
            # Get listings that need analysis
            result = await session.execute(
                select(ScrapedListing).where(
                    and_(
                        ScrapedListing.status == ListingStatus.ACTIVE,
                        ScrapedListing.last_analyzed_at == None
                    )
                ).limit(20)  # Process in batches
            )
            listings = result.scalars().all()
            
            if not listings:
                logger.debug("No new listings to analyze")
                return
            
            logger.info(f"Analyzing {len(listings)} new listings...")
            
            for listing in listings:
                try:
                    # Run Gemini analysis
                    analysis = await gemini_analyzer.analyze_listing(
                        title=listing.title,
                        description=listing.description or "",
                        image_urls=listing.image_urls[:2] if listing.image_urls else None,
                    )
                    
                    if "error" in analysis:
                        logger.warning(f"Analysis failed for {listing.url}: {analysis['error']}")
                        continue
                    
                    # Update listing with analysis results
                    listing.gemini_analysis = analysis
                    listing.last_analyzed_at = datetime.now()
                    
                    # Extract identified product info
                    identification = analysis.get("identification", {})
                    listing.identified_product = identification.get("product_name", "")
                    listing.category = self._map_category(identification.get("category", ""))
                    
                    # Extract pricing info
                    pricing = analysis.get("pricing", {})
                    listing.estimated_market_price = pricing.get("market_price_avg", 0)
                    
                    # Extract demand info
                    demand = analysis.get("demand", {})
                    listing.estimated_velocity_days = demand.get("estimated_days_to_sell", 7)
                    
                    # Create opportunity with scoring
                    await self._create_opportunity(session, listing, analysis)
                    
                except Exception as e:
                    logger.error(f"Error analyzing listing {listing.url}: {e}")
                    continue
            
            await session.commit()
        
        logger.info("Analysis cycle complete")
    
    def _map_category(self, ai_category: str) -> Optional:
        """Map AI category string to database enum."""
        mapping = {
            "electronics": Category.ELECTRONICS,
            "videogames": Category.VIDEOGAMES,
            "sneakers": Category.SNEAKERS,
            "fashion": Category.FASHION,
            "lego": Category.LEGO,
        }
        cat = mapping.get(ai_category.lower())
        if cat:
            from database.models import ProductCategory
            return ProductCategory(cat.value)
        return None
    
    async def _create_opportunity(self, session: AsyncSession, listing: ScrapedListing, analysis: Dict):
        """Create an opportunity record with scoring."""
        # Get pricing data
        pricing = analysis.get("pricing", {})
        demand = analysis.get("demand", {})
        risk = analysis.get("risk_assessment", {})
        
        market_price = pricing.get("market_price_avg", 0)
        demand_level_str = demand.get("demand_level", "medium")
        days_to_sell = demand.get("estimated_days_to_sell", 7)
        
        # Map demand level to ratio
        demand_ratio_map = {"high": 0.8, "medium": 0.5, "low": 0.3}
        demand_ratio = demand_ratio_map.get(demand_level_str, 0.5)
        
        # Check for fraud
        is_suspicious = risk.get("is_suspicious", False)
        
        # Calculate score
        score_result = scorer.score_opportunity(
            purchase_price=listing.price,
            estimated_market_price=market_price,
            estimated_days_to_sell=days_to_sell,
            demand_ratio=demand_ratio,
            seller_rating=listing.seller_rating or 0,
            seller_num_sales=listing.seller_num_sales or 0,
            num_photos=listing.num_photos or 0,
        )
        
        # Only create opportunity if score meets minimum
        if score_result.total_score >= SCORE_MIN_NOTIFY:
            opportunity = Opportunity(
                listing_id=listing.id,
                total_score=score_result.total_score,
                margin_score=score_result.margin_score,
                velocity_score=score_result.velocity_score,
                demand_score=score_result.demand_score,
                reputation_bonus=score_result.reputation_bonus,
                photos_bonus=score_result.photos_bonus,
                estimated_market_price=market_price,
                purchase_price=listing.price,
                estimated_margin=score_result.estimated_margin,
                estimated_days_to_sell=days_to_sell,
                demand_ratio=demand_ratio,
                status=OpportunityStatus.NEW,
                is_fraud_suspect=is_suspicious,
                fraud_reason=",".join(risk.get("risk_reasons", [])) if is_suspicious else None,
            )
            session.add(opportunity)
            await session.flush()  # Get the ID
            
            # Send notification
            if not is_suspicious:
                await self._notify_opportunity(listing, opportunity, score_result)
    
    async def _notify_opportunity(self, listing: ScrapedListing, opportunity: Opportunity, score_result):
        """Send notification about an opportunity."""
        notification_data = {
            "id": opportunity.id,
            "product_name": listing.identified_product or listing.title,
            "price": listing.price,
            "market_price": opportunity.estimated_market_price,
            "margin": opportunity.estimated_margin,
            "days_to_sell": opportunity.estimated_days_to_sell,
            "seller_rating": listing.seller_rating or 0,
            "seller_sales": listing.seller_num_sales or 0,
            "num_photos": listing.num_photos or 0,
            "platform": listing.platform.value,
            "location": listing.location or "N/A",
            "url": listing.url,
            "score": opportunity.total_score,
            "notification_level": score_result.notification_level,
            "reasons": score_result.reasons,
            "image_url": listing.primary_image_url,
        }
        
        await telegram_notifier.notify_opportunity(notification_data)
        
        # Update opportunity status
        opportunity.status = OpportunityStatus.NOTIFIED
        opportunity.notified_at = datetime.now()
        opportunity.notification_level = score_result.notification_level
    
    # ==========================================
    # STATUS CHECK PIPELINE
    # ==========================================
    
    async def check_active_listings_status(self):
        """
        Check if active listings are still available.
        Mark sold/removed items and update statistics.
        """
        logger.info("Checking active listings status...")
        
        async with AsyncSessionLocal() as session:
            # Get active listings
            result = await session.execute(
                select(ScrapedListing).where(
                    ScrapedListing.status == ListingStatus.ACTIVE
                ).limit(50)
            )
            listings = result.scalars().all()
            
            sold_count = 0
            for listing in listings:
                try:
                    # Check status using appropriate scraper
                    if listing.platform == Platform.VINTED and self.vinted_scraper:
                        status = await self.vinted_scraper.check_item_status(listing.url)
                    elif listing.platform == Platform.WALLAPOP and self.wallapop_scraper:
                        status = await self.wallapop_scraper.check_item_status(listing.url)
                    else:
                        continue
                    
                    if status["status"] == "sold":
                        listing.status = ListingStatus.SOLD
                        listing.sold_at = datetime.now()
                        sold_count += 1
                        
                        # Record market price data
                        await self._record_sold_price(session, listing)
                    
                    elif status["status"] == "removed":
                        listing.status = ListingStatus.REMOVED
                    
                    elif status["status"] == "active" and status["price"] != listing.price:
                        listing.price = status["price"]
                        listing.price_changed_at = datetime.now()
                        listing.last_analyzed_at = None  # Mark for re-analysis
                    
                    listing.last_seen_at = datetime.now()
                    
                except Exception as e:
                    logger.error(f"Error checking status for {listing.url}: {e}")
                    continue
            
            await session.commit()
        
        logger.info(f"Status check complete: {sold_count} items sold")
    
    async def _record_sold_price(self, session: AsyncSession, listing: ScrapedListing):
        """Record a sold price for market price database."""
        if listing.identified_product:
            market_price = MarketPrice(
                product_name=listing.identified_product,
                platform=listing.platform,
                sold_price=listing.price,
                listing_url=listing.url,
                listing_title=listing.title,
                sold_date=datetime.now(),
            )
            session.add(market_price)
    
    # ==========================================
    # DAILY SUMMARY
    # ==========================================
    
    async def send_daily_summary(self):
        """Send daily summary notification."""
        logger.info("Generating daily summary...")
        
        today = datetime.now().date()
        yesterday = today - timedelta(days=1)
        
        async with AsyncSessionLocal() as session:
            # Count today's stats
            scrape_result = await session.execute(
                select(func.sum(ScrapeLog.items_found)).where(
                    func.date(ScrapeLog.started_at) == yesterday
                )
            )
            total_scanned = scrape_result.scalar() or 0
            
            opp_result = await session.execute(
                select(func.count(Opportunity.id)).where(
                    func.date(Opportunity.created_at) == yesterday
                )
            )
            opportunities_found = opp_result.scalar() or 0
            
            notif_result = await session.execute(
                select(func.count(Opportunity.id)).where(
                    and_(
                        func.date(Opportunity.notified_at) == yesterday,
                        Opportunity.status == OpportunityStatus.NOTIFIED
                    )
                )
            )
            notifications_sent = notif_result.scalar() or 0
            
            # Calculate margins
            margin_result = await session.execute(
                select(
                    func.max(Opportunity.estimated_margin),
                    func.avg(Opportunity.estimated_margin)
                ).where(
                    func.date(Opportunity.created_at) == yesterday
                )
            )
            margin_row = margin_result.one_or_none()
            best_margin = margin_row[0] or 0
            avg_margin = margin_row[1] or 0
            
            # Get top opportunities
            top_result = await session.execute(
                select(Opportunity)
                .join(ScrapedListing)
                .where(func.date(Opportunity.created_at) == yesterday)
                .order_by(desc(Opportunity.total_score))
                .limit(5)
            )
            top_opps = top_result.scalars().all()
            
            top_opportunities = []
            for opp in top_opps:
                listing = await session.get(ScrapedListing, opp.listing_id)
                if listing:
                    top_opportunities.append({
                        "product_name": listing.identified_product or listing.title[:40],
                        "margin": opp.estimated_margin,
                        "score": opp.total_score,
                    })
        
        summary_data = {
            "date": yesterday.strftime("%d/%m/%Y"),
            "total_scanned": total_scanned,
            "opportunities_found": opportunities_found,
            "notifications_sent": notifications_sent,
            "purchases_made": 0,
            "best_margin": best_margin,
            "avg_margin": avg_margin,
            "total_profit": 0,
            "top_opportunities": top_opportunities,
        }
        
        await telegram_notifier.send_daily_summary(summary_data)
        logger.info("Daily summary sent")
    
    # ==========================================
    # MARKET PRICE UPDATE
    # ==========================================
    
    async def update_market_prices(self):
        """Update market price references from sold data."""
        logger.info("Updating market prices from sold data...")
        
        async with AsyncSessionLocal() as session:
            # Get all products with sold data
            result = await session.execute(
                select(
                    MarketPrice.product_name,
                    func.avg(MarketPrice.sold_price),
                    func.count(MarketPrice.id)
                ).where(
                    MarketPrice.sold_date >= datetime.now() - timedelta(days=30)
                ).group_by(MarketPrice.product_name)
                .having(func.count(MarketPrice.id) >= 5)
            )
            
            price_data = result.all()
            
            for product_name, avg_price, count in price_data:
                # Update monitored products
                mon_result = await session.execute(
                    select(MonitoredProduct).where(
                        MonitoredProduct.name == product_name
                    )
                )
                monitored = mon_result.scalar_one_or_none()
                
                if monitored:
                    monitored.reference_price_used_avg = avg_price
                    monitored.num_data_points = count
                    monitored.last_price_update = datetime.now()
            
            await session.commit()
        
        logger.info(f"Updated market prices for {len(price_data)} products")
    
    # ==========================================
    # UTILITY
    # ==========================================
    
    async def _log_scrape_cycle(self, platform: str, items_found: int, items_new: int,
                                items_updated: int, duration_seconds: float, search_query: str):
        """Log a scraping cycle."""
        async with AsyncSessionLocal() as session:
            log = ScrapeLog(
                platform=Platform.VINTED if platform == "vinted" else Platform.WALLAPOP,
                search_query=search_query,
                items_found=items_found,
                items_new=items_new,
                items_updated=items_updated,
                duration_seconds=duration_seconds,
                success=True,
                finished_at=datetime.now(),
            )
            session.add(log)
            await session.commit()
    
    async def get_system_status(self) -> Dict:
        """Get current system status for dashboard/API."""
        return {
            "is_initialized": self._is_initialized,
            "vinted_running": self.vinted_scraper.is_running if self.vinted_scraper else False,
            "wallapop_running": self.wallapop_scraper.is_running if self.wallapop_scraper else False,
            "timestamp": datetime.now().isoformat(),
        }


# Singleton instance
orchestrator = Orchestrator()
