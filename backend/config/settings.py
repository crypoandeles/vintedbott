"""
ResellingAgent - Configuration Settings
Loads environment variables and provides typed configuration.
"""

import json
from typing import List, Dict, Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Application
    app_name: str = "ResellingAgent"
    app_env: str = "development"
    debug: bool = True
    log_level: str = "INFO"
    
    # Database
    database_url: str = "postgresql+asyncpg://reselling:reselling@localhost:5432/reselling_agent"
    database_url_sync: str = "postgresql://reselling:reselling@localhost:5432/reselling_agent"
    
    # Redis
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"
    
    # Gemini AI
    gemini_api_key: str = ""
    gemini_model: str = "gemini-pro"
    
    # Telegram Bot
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    
    # Platform Accounts
    vinted_accounts: str = "[]"
    wallapop_accounts: str = "[]"
    
    # Proxy Configuration
    proxy_enabled: bool = False
    proxy_provider: str = ""
    proxy_api_key: str = ""
    
    # Scraping Configuration
    scrape_interval_high_demand: int = 600  # 10 minutes
    scrape_interval_medium_demand: int = 1800  # 30 minutes
    scrape_interval_low_demand: int = 3600  # 1 hour
    max_concurrent_scrapers: int = 3
    request_timeout: int = 30
    
    # Scoring Thresholds
    score_notify_min: int = 70
    score_urgent: int = 85
    score_auto_buy: int = 95
    
    # Auto Purchase
    auto_buy_max_amount: float = 100.0
    auto_buy_weekly_limit: int = 1
    auto_buy_total_fund: float = 400.0
    auto_buy_reserve: float = 100.0
    auto_buy_confirmation_timeout: int = 300  # 5 minutes
    
    # Business Rules
    min_profit_eur: float = 20.0
    packaging_cost_eur: float = 1.0
    min_product_price_auto_buy: float = 60.0
    min_discount_percent_auto_buy: float = 50.0
    min_seller_rating: float = 3.5
    min_seller_sales: int = 5
    max_days_for_sale: int = 7
    
    # API Server
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    
    # Frontend
    frontend_url: str = "http://localhost:3000"
    
    def get_vinted_accounts(self) -> List[Dict[str, str]]:
        """Parse Vinted accounts from JSON string."""
        try:
            return json.loads(self.vinted_accounts)
        except (json.JSONDecodeError, TypeError):
            return []
    
    def get_wallapop_accounts(self) -> List[Dict[str, str]]:
        """Parse Wallapop accounts from JSON string."""
        try:
            return json.loads(self.wallapop_accounts)
        except (json.JSONDecodeError, TypeError):
            return []
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# Global settings instance
settings = Settings()
