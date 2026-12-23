"""
ResellingAgent - Categories and Products Configuration
Defines product categories, search terms, and priority levels.
"""

from typing import List, Dict
from dataclasses import dataclass, field
from enum import Enum


class DemandLevel(Enum):
    """Demand level for scraping frequency."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Category(Enum):
    """Product categories."""
    ELECTRONICS = "electronics"
    VIDEOGAMES = "videogames"
    SNEAKERS = "sneakers"
    FASHION = "fashion"
    LEGO = "lego"


@dataclass
class Product:
    """A specific product to monitor."""
    name: str
    search_terms: List[str]
    category: Category
    demand_level: DemandLevel
    reference_price_new: float  # Price new (for reference)
    reference_price_used_avg: float = 0.0  # Average used price (updated from data)
    min_profit: float = 20.0
    enabled: bool = True
    keywords_exclude: List[str] = field(default_factory=list)
    
    def get_search_queries(self) -> List[str]:
        """Get all search queries for this product."""
        return self.search_terms


@dataclass
class CategoryConfig:
    """Configuration for a product category."""
    name: str
    category: Category
    demand_level: DemandLevel
    vinted_category_id: str  # Vinted category URL parameter
    wallapop_category_id: str  # Wallapop category URL parameter
    products: List[Product] = field(default_factory=list)


# ============================================
# PRODUCT DATABASE - Initial List
# ============================================

PRODUCTS_DATABASE: List[Product] = [
    # === ELECTRONICS (High Demand) ===
    Product(
        name="Apple AirPods Pro 2",
        search_terms=["AirPods Pro 2", "AirPods Pro segunda generacion", "AirPods Pro 2nd gen"],
        category=Category.ELECTRONICS,
        demand_level=DemandLevel.HIGH,
        reference_price_new=279.0,
        reference_price_used_avg=180.0,
        keywords_exclude=["funda", "case", "replica", "fake"]
    ),
    Product(
        name="Apple AirPods 3",
        search_terms=["AirPods 3", "AirPods tercera generacion", "AirPods 3rd gen"],
        category=Category.ELECTRONICS,
        demand_level=DemandLevel.HIGH,
        reference_price_new=199.0,
        reference_price_used_avg=120.0,
        keywords_exclude=["funda", "case", "replica", "fake", "1", "2", "pro"]
    ),
    Product(
        name="Sony WH-1000XM5",
        search_terms=["Sony WH-1000XM5", "Sony XM5", "WH1000XM5"],
        category=Category.ELECTRONICS,
        demand_level=DemandLevel.HIGH,
        reference_price_new=399.0,
        reference_price_used_avg=250.0,
        keywords_exclude=["replica", "fake", "xm4", "xm3"]
    ),
    Product(
        name="Samsung Galaxy Buds2 Pro",
        search_terms=["Galaxy Buds2 Pro", "Samsung Buds2 Pro", "Galaxy Buds Pro 2"],
        category=Category.ELECTRONICS,
        demand_level=DemandLevel.HIGH,
        reference_price_new=229.0,
        reference_price_used_avg=130.0,
        keywords_exclude=["replica", "fake", "buds", "buds+"]
    ),
    Product(
        name="iPad 9th Gen",
        search_terms=["iPad 9", "iPad 2021", "iPad 10.2 2021"],
        category=Category.ELECTRONICS,
        demand_level=DemandLevel.HIGH,
        reference_price_new=379.0,
        reference_price_used_avg=250.0,
        keywords_exclude=["funda", "case", "replica", "mini", "air", "pro"]
    ),
    Product(
        name="JBL Charge 5",
        search_terms=["JBL Charge 5", "JBL Charge5"],
        category=Category.ELECTRONICS,
        demand_level=DemandLevel.MEDIUM,
        reference_price_new=189.0,
        reference_price_used_avg=110.0,
        keywords_exclude=["replica", "fake", "charge 4", "flip"]
    ),
    Product(
        name="Nintendo Switch OLED",
        search_terms=["Switch OLED", "Nintendo Switch OLED", "Switch oled blanca", "Switch oled negra"],
        category=Category.ELECTRONICS,
        demand_level=DemandLevel.HIGH,
        reference_price_new=349.0,
        reference_price_used_avg=250.0,
        keywords_exclude=["funda", "case", "replica", "switch lite", "switch normal"]
    ),
    
    # === VIDEOGAMES (High Demand) ===
    Product(
        name="PlayStation 5",
        search_terms=["PS5", "PlayStation 5", "PS5 disco", "PS5 digital"],
        category=Category.VIDEOGAMES,
        demand_level=DemandLevel.HIGH,
        reference_price_new=549.0,
        reference_price_used_avg=400.0,
        keywords_exclude=["replica", "fake", "mando", "control", "juego"]
    ),
    Product(
        name="Nintendo Switch",
        search_terms=["Nintendo Switch", "Switch v2", "Switch neon"],
        category=Category.VIDEOGAMES,
        demand_level=DemandLevel.HIGH,
        reference_price_new=319.0,
        reference_price_used_avg=200.0,
        keywords_exclude=["funda", "case", "replica", "lite", "oled", "juego"]
    ),
    Product(
        name="Zelda Tears of the Kingdom",
        search_terms=["Zelda Tears Kingdom", "Zelda TOTK", "Tears of the Kingdom switch"],
        category=Category.VIDEOGAMES,
        demand_level=DemandLevel.HIGH,
        reference_price_new=69.99,
        reference_price_used_avg=45.0,
        keywords_exclude=["replica", "fake"]
    ),
    Product(
        name="God of War Ragnarok PS5",
        search_terms=["God of War Ragnarok", "GoW Ragnarok PS5"],
        category=Category.VIDEOGAMES,
        demand_level=DemandLevel.MEDIUM,
        reference_price_new=79.99,
        reference_price_used_avg=35.0,
        keywords_exclude=["replica", "fake", "ps4"]
    ),
    Product(
        name="Steam Deck",
        search_terms=["Steam Deck", "Steam Deck 64GB", "Steam Deck 256GB", "Steam Deck 512GB"],
        category=Category.VIDEOGAMES,
        demand_level=DemandLevel.HIGH,
        reference_price_new=679.0,
        reference_price_used_avg=450.0,
        keywords_exclude=["funda", "case", "replica", "fake"]
    ),
    
    # === SNEAKERS (Medium Demand) ===
    Product(
        name="Nike Air Force 1 White",
        search_terms=["Air Force 1 blancas", "AF1 blancas", "Nike Air Force 1 white"],
        category=Category.SNEAKERS,
        demand_level=DemandLevel.MEDIUM,
        reference_price_new=119.99,
        reference_price_used_avg=70.0,
        keywords_exclude=["replica", "fake", "niño", "kids"]
    ),
    Product(
        name="New Balance 550",
        search_terms=["New Balance 550", "NB 550", "NB550"],
        category=Category.SNEAKERS,
        demand_level=DemandLevel.MEDIUM,
        reference_price_new=129.99,
        reference_price_used_avg=80.0,
        keywords_exclude=["replica", "fake", "niño", "kids"]
    ),
    Product(
        name="Adidas Samba",
        search_terms=["Adidas Samba", "Samba OG", "Adidas Samba OG"],
        category=Category.SNEAKERS,
        demand_level=DemandLevel.MEDIUM,
        reference_price_new=109.99,
        reference_price_used_avg=75.0,
        keywords_exclude=["replica", "fake", "niño", "kids", "gomez"]
    ),
    Product(
        name="Nike Dunk Low",
        search_terms=["Nike Dunk Low", "Dunk Low", "Nike Dunk"],
        category=Category.SNEAKERS,
        demand_level=DemandLevel.MEDIUM,
        reference_price_new=119.99,
        reference_price_used_avg=75.0,
        keywords_exclude=["replica", "fake", "niño", "kids", "high"]
    ),
    
    # === FASHION (Medium Demand) ===
    Product(
        name="The North Face Nuptse",
        search_terms=["North Face Nuptse", "Nuptse", "The North Face plumifero"],
        category=Category.FASHION,
        demand_level=DemandLevel.MEDIUM,
        reference_price_new=300.0,
        reference_price_used_avg=180.0,
        keywords_exclude=["replica", "fake", "niño", "kids"]
    ),
    Product(
        name="Ralph Lauren Polo",
        search_terms=["Ralph Lauren polo", "Polo Ralph Lauren", "RL polo"],
        category=Category.FASHION,
        demand_level=DemandLevel.LOW,
        reference_price_new=130.0,
        reference_price_used_avg=60.0,
        keywords_exclude=["replica", "fake"]
    ),
    
    # === LEGO (Low Demand) ===
    Product(
        name="LEGO Star Wars",
        search_terms=["LEGO Star Wars", "LEGO estrella", "LEGO SW"],
        category=Category.LEGO,
        demand_level=DemandLevel.LOW,
        reference_price_new=0.0,  # Varies too much
        reference_price_used_avg=0.0,
        keywords_exclude=["replica", "fake", "compatible"]
    ),
    Product(
        name="LEGO Technic",
        search_terms=["LEGO Technic", "LEGO technic car", "LEGO tecnica"],
        category=Category.LEGO,
        demand_level=DemandLevel.LOW,
        reference_price_new=0.0,
        reference_price_used_avg=0.0,
        keywords_exclude=["replica", "fake", "compatible", "bloks"]
    ),
]


# ============================================
# CATEGORY CONFIGURATIONS
# ============================================

CATEGORY_CONFIGS: Dict[Category, CategoryConfig] = {
    Category.ELECTRONICS: CategoryConfig(
        name="Electrónica",
        category=Category.ELECTRONICS,
        demand_level=DemandLevel.HIGH,
        vinted_category_id="electronics",
        wallapop_category_id="electronics"
    ),
    Category.VIDEOGAMES: CategoryConfig(
        name="Videojuegos",
        category=Category.VIDEOGAMES,
        demand_level=DemandLevel.HIGH,
        vinted_category_id="gaming",
        wallapop_category_id="videojuegos"
    ),
    Category.SNEAKERS: CategoryConfig(
        name="Zapatillas",
        category=Category.SNEAKERS,
        demand_level=DemandLevel.MEDIUM,
        vinted_category_id="shoes",
        wallapop_category_id="moda"
    ),
    Category.FASHION: CategoryConfig(
        name="Moda de marca",
        category=Category.FASHION,
        demand_level=DemandLevel.MEDIUM,
        vinted_category_id="clothing",
        wallapop_category_id="moda"
    ),
    Category.LEGO: CategoryConfig(
        name="LEGO / Coleccionismo",
        category=Category.LEGO,
        demand_level=DemandLevel.LOW,
        vinted_category_id="toys",
        wallapop_category_id="juguetes"
    ),
}


def get_products_by_category(category: Category) -> List[Product]:
    """Get all products in a category."""
    return [p for p in PRODUCTS_DATABASE if p.category == category]


def get_products_by_demand(demand: DemandLevel) -> List[Product]:
    """Get all products with a specific demand level."""
    return [p for p in PRODUCTS_DATABASE if p.demand_level == demand]


def get_all_enabled_products() -> List[Product]:
    """Get all enabled products."""
    return [p for p in PRODUCTS_DATABASE if p.enabled]


def get_all_search_queries() -> List[str]:
    """Get all unique search queries across all products."""
    queries = set()
    for product in PRODUCTS_DATABASE:
        if product.enabled:
            queries.update(product.search_terms)
    return list(queries)
