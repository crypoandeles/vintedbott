"""
ResellingAgent - System Constants
"""

# ============================================
# PLATFORM CONSTANTS
# ============================================

# Vinted
VINTED_BASE_URL = "https://www.vinted.es"
VINTED_BASE_URL_EU = {
    "es": "https://www.vinted.es",
    "fr": "https://www.vinted.fr",
    "de": "https://www.vinted.de",
    "it": "https://www.vinted.it",
    "nl": "https://www.vinted.nl",
    "pt": "https://www.vinted.pt",
    "cz": "https://www.vinted.cz",
}
VINTED_SEARCH_URL = "{base}/catalog?search_text={query}&order=newest_first"
VINTED_ITEM_URL = "{base}/catalog/{item_id}"

# Wallapop
WALLAPOP_BASE_URL = "https://wallapop.com"
WALLAPOP_SEARCH_URL = "{base}/app/search?filters={{%22keywords%22:%22{query}%22}}&order=creation_date-des"
WALLAPOP_ITEM_URL = "{base}/app/product/{item_id}"

# ============================================
# SCRAPING CONSTANTS
# ============================================

MAX_PAGES_PER_SEARCH = 5
ITEMS_PER_PAGE = 20
MAX_IMAGES_TO_ANALYZE = 2  # First 2 images sent to Gemini
REQUEST_DELAY_MIN = 2.0  # seconds
REQUEST_DELAY_MAX = 5.0  # seconds
PAGE_LOAD_TIMEOUT = 30000  # milliseconds
SCROLL_PAUSE_TIME = 2.0  # seconds

# ============================================
# SCORING CONSTANTS
# ============================================

# Weights
WEIGHT_MARGIN = 0.50
WEIGHT_VELOCITY = 0.30
WEIGHT_DEMAND = 0.20

# Bonus/Penalties
BONUS_REPUTATION_MAX = 10
BONUS_PHOTOS_MAX = 5
PENALTY_SINGLE_PHOTO = -5

# Thresholds
SCORE_MIN_NOTIFY = 70
SCORE_URGENT = 85
SCORE_AUTO_BUY = 95

# Normalization ranges (adaptive - updated from data)
MARGIN_RANGE_DEFAULT = (20, 60)  # min, max margin in EUR
VELOCITY_RANGE_DEFAULT = (1, 7)  # min, max days
DEMAND_RANGE_DEFAULT = (0.1, 0.9)  # min, max demand ratio

# ============================================
# FRAUD DETECTION
# ============================================

FRAUD_PRICE_THRESHOLD = 0.30  # 30% of market price = suspicious
FRAUD_ACCOUNT_AGE_DAYS = 30  # Account newer than 30 days = suspicious
FRAUD_MIN_PHOTOS = 2  # Less than 2 photos = suspicious

# ============================================
# DATABASE
# ============================================

DB_POOL_SIZE = 10
DB_MAX_OVERFLOW = 20
DB_POOL_TIMEOUT = 30

# ============================================
# CELERY
# ============================================

CELERY_TASK_SOFT_TIME_LIMIT = 300  # 5 minutes
CELERY_TASK_TIME_LIMIT = 600  # 10 minutes
CELERY_WORKER_CONCURRENCY = 4

# ============================================
# NOTIFICATIONS
# ============================================

NOTIFICATION_RATE_LIMIT = 120  # seconds between notifications
DAILY_SUMMARY_TIME = "09:30"
MAX_ITEMS_IN_SUMMARY = 5

# ============================================
# AUTO PURCHASE
# ============================================

PURCHASE_CONFIRMATION_TIMEOUT = 300  # 5 minutes
PURCHASE_COOLDOWN_DAYS = 7
MAX_PURCHASE_AMOUNT = 100.0
TOTAL_FUND = 400.0
RESERVE_FUND = 100.0
