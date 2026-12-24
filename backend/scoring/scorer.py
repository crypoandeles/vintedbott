"""
ResellingAgent - Scoring Engine
Calculates opportunity scores based on margin, velocity, demand, and quality factors.
"""

from typing import Optional, Dict, List
from dataclasses import dataclass
from loguru import logger

from config.constants import (
    WEIGHT_MARGIN, WEIGHT_VELOCITY, WEIGHT_DEMAND,
    BONUS_REPUTATION_MAX, BONUS_PHOTOS_MAX, PENALTY_SINGLE_PHOTO,
    SCORE_MIN_NOTIFY, SCORE_URGENT, SCORE_AUTO_BUY,
    MARGIN_RANGE_DEFAULT, VELOCITY_RANGE_DEFAULT, DEMAND_RANGE_DEFAULT
)
from config.settings import settings


@dataclass
class ScoreResult:
    """Result of scoring an opportunity."""
    total_score: float
    margin_score: float
    velocity_score: float
    demand_score: float
    reputation_bonus: float
    photos_bonus: float
    estimated_margin: float
    estimated_days_to_sell: float
    demand_ratio: float
    notification_level: str  # "none", "standard", "urgent", "max"
    is_auto_buy_candidate: bool
    reasons: List[str]


class Scorer:
    """
    Calculates opportunity scores using weighted factors.
    Supports adaptive normalization based on market data.
    """
    
    def __init__(self):
        # Adaptive ranges (updated from real data)
        self.margin_range = MARGIN_RANGE_DEFAULT
        self.velocity_range = VELOCITY_RANGE_DEFAULT
        self.demand_range = DEMAND_RANGE_DEFAULT
    
    def update_ranges(self, margin_range: tuple, velocity_range: tuple, demand_range: tuple):
        """Update normalization ranges from real market data."""
        self.margin_range = margin_range
        self.velocity_range = velocity_range
        self.demand_range = demand_range
        logger.info(f"Scorer ranges updated - Margin: {margin_range}, Velocity: {velocity_range}, Demand: {demand_range}")
    
    def _normalize(self, value: float, min_val: float, max_val: float) -> float:
        """Normalize a value to 0-100 scale."""
        if max_val <= min_val:
            return 50.0
        normalized = (value - min_val) / (max_val - min_val)
        return max(0.0, min(100.0, normalized * 100))
    
    def _calculate_margin_score(self, margin: float) -> float:
        """Calculate margin component score (0-100)."""
        return self._normalize(
            margin,
            self.margin_range[0],
            self.margin_range[1]
        )
    
    def _calculate_velocity_score(self, days_to_sell: float) -> float:
        """
        Calculate velocity component score (0-100).
        Lower days = higher score (faster sale is better).
        """
        # Invert: fewer days = higher score
        max_days = self.velocity_range[1]
        min_days = self.velocity_range[0]
        
        if days_to_sell <= min_days:
            return 100.0
        if days_to_sell >= max_days:
            return 0.0
        
        # Linear interpolation (inverted)
        score = 100.0 * (1 - (days_to_sell - min_days) / (max_days - min_days))
        return max(0.0, min(100.0, score))
    
    def _calculate_demand_score(self, demand_ratio: float) -> float:
        """Calculate demand component score (0-100)."""
        return self._normalize(
            demand_ratio,
            self.demand_range[0],
            self.demand_range[1]
        )
    
    def _calculate_reputation_bonus(self, seller_rating: float, num_sales: int) -> float:
        """
        Calculate reputation bonus/penalty.
        Returns value between -BONUS_REPUTATION_MAX and +BONUS_REPUTATION_MAX.
        """
        if num_sales == 0:
            return -BONUS_REPUTATION_MAX  # Penalty for no sales history
        
        if num_sales < settings.min_seller_sales:
            # Partial penalty for few sales
            penalty = -BONUS_REPUTATION_MAX * (1 - num_sales / settings.min_seller_sales)
            return penalty
        
        # Positive bonus for good reputation
        if seller_rating >= 4.5 and num_sales >= 20:
            return BONUS_REPUTATION_MAX
        elif seller_rating >= 4.0 and num_sales >= 10:
            return BONUS_REPUTATION_MAX * 0.7
        elif seller_rating >= settings.min_seller_rating:
            return BONUS_REPUTATION_MAX * 0.4
        else:
            return -BONUS_REPUTATION_MAX * 0.5
    
    def _calculate_photos_bonus(self, num_photos: int) -> float:
        """
        Calculate photos bonus/penalty.
        More photos = more trust.
        """
        if num_photos <= 0:
            return -BONUS_PHOTOS_MAX
        
        if num_photos == 1:
            return PENALTY_SINGLE_PHOTO
        
        if num_photos == 2:
            return 0.0
        
        if num_photos >= 5:
            return BONUS_PHOTOS_MAX
        
        # Linear scaling for 3-4 photos
        return BONUS_PHOTOS_MAX * (num_photos - 2) / 3
    
    def _determine_notification_level(self, score: float) -> str:
        """Determine notification level based on score."""
        if score >= SCORE_AUTO_BUY:
            return "max"
        elif score >= SCORE_URGENT:
            return "urgent"
        elif score >= SCORE_MIN_NOTIFY:
            return "standard"
        else:
            return "none"
    
    def score_opportunity(
        self,
        purchase_price: float,
        estimated_market_price: float,
        estimated_days_to_sell: float,
        demand_ratio: float,
        seller_rating: float = 0.0,
        seller_num_sales: int = 0,
        num_photos: int = 0,
        packaging_cost: float = None,
    ) -> ScoreResult:
        """
        Calculate the full opportunity score.
        
        Args:
            purchase_price: Price to buy the item
            estimated_market_price: Estimated selling price
            estimated_days_to_sell: Estimated days until sold
            demand_ratio: Ratio of sold/total similar items (0-1)
            seller_rating: Seller's average rating
            seller_num_sales: Number of seller's completed sales
            num_photos: Number of photos in listing
            packaging_cost: Packaging cost (default from settings)
        
        Returns:
            ScoreResult with all scoring details
        """
        packaging = packaging_cost if packaging_cost is not None else settings.packaging_cost_eur
        
        # Calculate net margin
        estimated_margin = estimated_market_price - purchase_price - packaging
        
        # If margin is below minimum, low score
        if estimated_margin < settings.min_profit_eur:
            return ScoreResult(
                total_score=0.0,
                margin_score=0.0,
                velocity_score=0.0,
                demand_score=0.0,
                reputation_bonus=0.0,
                photos_bonus=0.0,
                estimated_margin=estimated_margin,
                estimated_days_to_sell=estimated_days_to_sell,
                demand_ratio=demand_ratio,
                notification_level="none",
                is_auto_buy_candidate=False,
                reasons=[f"Margen insuficiente: {estimated_margin:.2f}€ (mínimo {settings.min_profit_eur}€)"]
            )
        
        # Calculate component scores
        margin_score = self._calculate_margin_score(estimated_margin)
        velocity_score = self._calculate_velocity_score(estimated_days_to_sell)
        demand_score = self._calculate_demand_score(demand_ratio)
        
        # Calculate bonuses
        reputation_bonus = self._calculate_reputation_bonus(seller_rating, seller_num_sales)
        photos_bonus = self._calculate_photos_bonus(num_photos)
        
        # Calculate total score
        total_score = (
            margin_score * WEIGHT_MARGIN +
            velocity_score * WEIGHT_VELOCITY +
            demand_score * WEIGHT_DEMAND +
            reputation_bonus +
            photos_bonus
        )
        
        # Clamp to 0-100+
        total_score = max(0.0, total_score)
        
        # Determine notification level
        notification_level = self._determine_notification_level(total_score)
        
        # Check auto-buy eligibility
        is_auto_buy = self._check_auto_buy_eligibility(
            total_score=total_score,
            purchase_price=purchase_price,
            estimated_market_price=estimated_market_price,
            seller_num_sales=seller_num_sales,
            seller_rating=seller_rating,
        )
        
        # Build reasons list
        reasons = []
        if margin_score >= 70:
            reasons.append(f"Excelente margen: {estimated_margin:.2f}€")
        if velocity_score >= 70:
            reasons.append(f"Venta rápida estimada: {estimated_days_to_sell:.1f} días")
        if demand_score >= 70:
            reasons.append(f"Alta demanda: {demand_ratio:.0%} ratio vendidos")
        if reputation_bonus > 0:
            reasons.append(f"Vendedor fiable: {seller_rating}/5 ({num_photos} ventas)")
        if photos_bonus > 0:
            reasons.append(f"Buenas fotos: {num_photos} imágenes")
        
        return ScoreResult(
            total_score=round(total_score, 1),
            margin_score=round(margin_score, 1),
            velocity_score=round(velocity_score, 1),
            demand_score=round(demand_score, 1),
            reputation_bonus=round(reputation_bonus, 1),
            photos_bonus=round(photos_bonus, 1),
            estimated_margin=round(estimated_margin, 2),
            estimated_days_to_sell=round(estimated_days_to_sell, 1),
            demand_ratio=round(demand_ratio, 3),
            notification_level=notification_level,
            is_auto_buy_candidate=is_auto_buy,
            reasons=reasons,
        )
    
    def _check_auto_buy_eligibility(
        self,
        total_score: float,
        purchase_price: float,
        estimated_market_price: float,
        seller_num_sales: int,
        seller_rating: float,
    ) -> bool:
        """Check if this opportunity qualifies for automatic purchase."""
        # Must meet score threshold
        if total_score < SCORE_AUTO_BUY:
            return False
        
        # Must meet minimum price
        if purchase_price < settings.min_product_price_auto_buy:
            return False
        
        # Must be sufficiently below market price
        discount_pct = ((estimated_market_price - purchase_price) / estimated_market_price) * 100
        if discount_pct < settings.min_discount_percent_auto_buy:
            return False
        
        # Seller MUST have sales history (critical rule)
        if seller_num_sales < settings.min_seller_sales:
            return False
        
        # Seller must have good rating
        if seller_rating < settings.min_seller_rating:
            return False
        
        return True


# Singleton instance
scorer = Scorer()
