"""
ResellingAgent - Database Models
SQLAlchemy models for all database tables.
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, 
    Text, JSON, Enum as SAEnum, ForeignKey, Index, func
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import relationship, DeclarativeBase
import enum


class Base(DeclarativeBase):
    """Base class for all models."""
    pass


# ============================================
# ENUMS
# ============================================

class Platform(str, enum.Enum):
    VINTED = "vinted"
    WALLAPOP = "wallapop"


class ProductCategory(str, enum.Enum):
    ELECTRONICS = "electronics"
    VIDEOGAMES = "videogames"
    SNEAKERS = "sneakers"
    FASHION = "fashion"
    LEGO = "lego"


class ListingStatus(str, enum.Enum):
    ACTIVE = "active"
    SOLD = "sold"
    REMOVED = "removed"
    EXPIRED = "expired"


class OpportunityStatus(str, enum.Enum):
    NEW = "new"
    NOTIFIED = "notified"
    INTERESTING = "interesting"
    PURCHASED = "purchased"
    IGNORED = "ignored"
    EXPIRED = "expired"


class PurchaseStatus(str, enum.Enum):
    PENDING_CONFIRMATION = "pending_confirmation"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    PURCHASING = "purchasing"
    PURCHASED = "purchased"
    RECEIVED = "received"
    LISTED_FOR_SALE = "listed_for_sale"
    SOLD = "sold"


class DemandLevel(str, enum.Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


# ============================================
# MODELS
# ============================================

class ScrapedListing(Base):
    """
    A listing found during scraping.
    Identified by unique URL. Re-analyzed if price changes.
    """
    __tablename__ = "scraped_listings"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    url = Column(String(500), unique=True, nullable=False, index=True)
    platform = Column(SAEnum(Platform), nullable=False)
    external_id = Column(String(200), nullable=True)  # Platform's item ID
    
    # Product info
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    price = Column(Float, nullable=False)
    original_price = Column(Float, nullable=True)  # Price before any change
    currency = Column(String(3), default="EUR")
    
    # Images
    image_urls = Column(JSON, nullable=True)  # List of image URLs
    primary_image_url = Column(String(500), nullable=True)
    
    # Category & identification
    category = Column(SAEnum(ProductCategory), nullable=True)
    identified_product = Column(String(300), nullable=True)  # AI identified product name
    identified_product_id = Column(Integer, nullable=True)  # FK to monitored_products
    
    # Seller info
    seller_name = Column(String(200), nullable=True)
    seller_rating = Column(Float, nullable=True)
    seller_num_sales = Column(Integer, nullable=True)
    seller_account_age_days = Column(Integer, nullable=True)
    seller_url = Column(String(500), nullable=True)
    
    # Location
    location = Column(String(200), nullable=True)
    country = Column(String(2), nullable=True)
    
    # Status
    status = Column(SAEnum(ListingStatus), default=ListingStatus.ACTIVE)
    num_photos = Column(Integer, default=0)
    num_likes = Column(Integer, default=0)
    
    # AI Analysis
    gemini_analysis = Column(JSON, nullable=True)  # Full Gemini analysis result
    estimated_market_price = Column(Float, nullable=True)
    estimated_velocity_days = Column(Float, nullable=True)
    
    # Timestamps
    first_seen_at = Column(DateTime, default=func.now())
    last_seen_at = Column(DateTime, default=func.now(), onupdate=func.now())
    last_analyzed_at = Column(DateTime, nullable=True)
    sold_at = Column(DateTime, nullable=True)
    price_changed_at = Column(DateTime, nullable=True)
    
    # Relationships
    opportunities = relationship("Opportunity", back_populates="listing", lazy="selectin")
    
    __table_args__ = (
        Index('idx_listing_platform_status', 'platform', 'status'),
        Index('idx_listing_category', 'category'),
        Index('idx_listing_identified', 'identified_product_id'),
    )
    
    def __repr__(self):
        return f"<Listing {self.id}: {self.title[:50]} - {self.price}€ ({self.platform.value})>"


class Opportunity(Base):
    """
    A scored opportunity detected from a listing.
    """
    __tablename__ = "opportunities"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    listing_id = Column(Integer, ForeignKey("scraped_listings.id"), nullable=False)
    
    # Scoring
    total_score = Column(Float, nullable=False)
    margin_score = Column(Float, nullable=True)
    velocity_score = Column(Float, nullable=True)
    demand_score = Column(Float, nullable=True)
    reputation_bonus = Column(Float, default=0)
    photos_bonus = Column(Float, default=0)
    
    # Financial
    estimated_market_price = Column(Float, nullable=False)
    purchase_price = Column(Float, nullable=False)
    estimated_margin = Column(Float, nullable=False)
    margin_percentage = Column(Float, nullable=True)
    
    # Velocity
    estimated_days_to_sell = Column(Float, nullable=True)
    
    # Demand
    demand_ratio = Column(Float, nullable=True)
    similar_sold_count = Column(Integer, nullable=True)
    
    # Status
    status = Column(SAEnum(OpportunityStatus), default=OpportunityStatus.NEW)
    is_fraud_suspect = Column(Boolean, default=False)
    fraud_reason = Column(String(500), nullable=True)
    
    # Notification
    notified_at = Column(DateTime, nullable=True)
    notification_level = Column(String(20), nullable=True)  # standard, urgent, max
    
    # Timestamps
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    expires_at = Column(DateTime, nullable=True)
    
    # Relationships
    listing = relationship("ScrapedListing", back_populates="opportunities")
    purchase = relationship("Purchase", back_populates="opportunity", uselist=False)
    
    __table_args__ = (
        Index('idx_opp_score', 'total_score'),
        Index('idx_opp_status_score', 'status', 'total_score'),
    )
    
    def __repr__(self):
        return f"<Opportunity {self.id}: Score={self.total_score:.1f} Margin={self.estimated_margin:.2f}€>"


class MonitoredProduct(Base):
    """
    A product being actively monitored.
    Part of the user's watchlist.
    """
    __tablename__ = "monitored_products"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(300), nullable=False)
    category = Column(SAEnum(ProductCategory), nullable=False)
    demand_level = Column(SAEnum(DemandLevel), nullable=False)
    
    # Search
    search_terms = Column(JSON, nullable=False)  # List of search terms
    keywords_exclude = Column(JSON, nullable=True)  # List of excluded keywords
    
    # Pricing (updated from market data)
    reference_price_new = Column(Float, nullable=True)
    reference_price_used_avg = Column(Float, nullable=True)
    reference_price_used_median = Column(Float, nullable=True)
    reference_price_min = Column(Float, nullable=True)
    reference_price_max = Column(Float, nullable=True)
    num_data_points = Column(Integer, default=0)  # How many sold items used for pricing
    
    # Velocity data
    avg_days_to_sell = Column(Float, nullable=True)
    median_days_to_sell = Column(Float, nullable=True)
    
    # Demand data
    demand_ratio = Column(Float, nullable=True)  # sold / (sold + active)
    total_sold_last_30d = Column(Integer, default=0)
    total_active = Column(Integer, default=0)
    
    # Status
    enabled = Column(Boolean, default=True)
    added_by_user = Column(Boolean, default=False)  # True if manually added
    
    # Timestamps
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    last_price_update = Column(DateTime, nullable=True)
    
    __table_args__ = (
        Index('idx_product_category', 'category'),
        Index('idx_product_demand', 'demand_level'),
    )
    
    def __repr__(self):
        return f"<MonitoredProduct {self.id}: {self.name} ({self.category.value})>"


class MarketPrice(Base):
    """
    Historical market price data for products.
    Used for adaptive normalization and price reference.
    """
    __tablename__ = "market_prices"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    product_name = Column(String(300), nullable=False, index=True)
    platform = Column(SAEnum(Platform), nullable=False)
    
    # Price data
    sold_price = Column(Float, nullable=False)
    listing_price = Column(Float, nullable=True)  # Original listing price
    
    # Metadata
    listing_url = Column(String(500), nullable=True)
    listing_title = Column(String(500), nullable=True)
    
    # Timestamps
    sold_date = Column(DateTime, nullable=False)
    recorded_at = Column(DateTime, default=func.now())
    
    __table_args__ = (
        Index('idx_market_product_platform', 'product_name', 'platform'),
        Index('idx_market_sold_date', 'sold_date'),
    )


class Purchase(Base):
    """
    Tracks a purchase (automatic or manual).
    """
    __tablename__ = "purchases"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    opportunity_id = Column(Integer, ForeignKey("opportunities.id"), nullable=True)
    listing_id = Column(Integer, ForeignKey("scraped_listings.id"), nullable=False)
    
    # Purchase details
    purchase_price = Column(Float, nullable=False)
    is_automatic = Column(Boolean, default=False)
    payment_method = Column(String(50), nullable=True)  # revolut, paypal, etc.
    
    # Sale details (filled when listed for sale)
    sale_listing_url = Column(String(500), nullable=True)
    sale_price = Column(Float, nullable=True)
    sale_platform = Column(SAEnum(Platform), nullable=True)
    
    # Status tracking
    status = Column(SAEnum(PurchaseStatus), default=PurchaseStatus.PENDING_CONFIRMATION)
    
    # Auto-purchase specific
    confirmation_sent_at = Column(DateTime, nullable=True)
    confirmation_response = Column(String(10), nullable=True)  # YES, NO, TIMEOUT
    purchase_executed_at = Column(DateTime, nullable=True)
    
    # Financial tracking
    shipping_cost = Column(Float, default=0.0)
    packaging_cost = Column(Float, default=1.0)
    platform_fee = Column(Float, default=0.0)
    total_cost = Column(Float, nullable=True)  # purchase + shipping + packaging + fees
    profit = Column(Float, nullable=True)  # sale_price - total_cost
    
    # Timestamps
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    received_at = Column(DateTime, nullable=True)
    listed_at = Column(DateTime, nullable=True)
    sold_at = Column(DateTime, nullable=True)
    
    # Relationships
    opportunity = relationship("Opportunity", back_populates="purchase")
    listing = relationship("ScrapedListing")
    
    def __repr__(self):
        return f"<Purchase {self.id}: {self.purchase_price}€ ({self.status.value})>"


class ScrapeLog(Base):
    """
    Log of scraping operations for monitoring and debugging.
    """
    __tablename__ = "scrape_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(SAEnum(Platform), nullable=False)
    search_query = Column(String(300), nullable=True)
    
    # Results
    items_found = Column(Integer, default=0)
    items_new = Column(Integer, default=0)
    items_updated = Column(Integer, default=0)
    items_sold = Column(Integer, default=0)
    opportunities_found = Column(Integer, default=0)
    
    # Performance
    duration_seconds = Column(Float, nullable=True)
    success = Column(Boolean, default=True)
    error_message = Column(Text, nullable=True)
    
    # Account used
    account_email = Column(String(200), nullable=True)
    proxy_used = Column(String(200), nullable=True)
    
    # Timestamps
    started_at = Column(DateTime, default=func.now())
    finished_at = Column(DateTime, nullable=True)
    
    __table_args__ = (
        Index('idx_scrape_platform_time', 'platform', 'started_at'),
    )


class SystemConfig(Base):
    """
    Runtime configuration that can be changed from dashboard.
    """
    __tablename__ = "system_config"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    key = Column(String(100), unique=True, nullable=False)
    value = Column(Text, nullable=False)
    value_type = Column(String(20), default="string")  # string, int, float, bool, json
    description = Column(String(500), nullable=True)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    def __repr__(self):
        return f"<SystemConfig {self.key}={self.value}>"
