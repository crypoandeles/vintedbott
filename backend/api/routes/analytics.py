"""
ResellingAgent - Analytics API Routes
"""

from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, desc
from pydantic import BaseModel

from database.connection import get_async_session
from database.models import (
    Opportunity, ScrapedListing, MarketPrice,
    ScrapeLog, Purchase, ListingStatus, Platform
)

router = APIRouter()


class OverviewStats(BaseModel):
    total_listings: int
    active_opportunities: int
    total_purchases: int
    total_profit: float
    avg_margin: float
    today_scanned: int
    today_opportunities: int


@router.get("/overview")
async def get_overview(db: AsyncSession = Depends(get_async_session)):
    """Get dashboard overview statistics."""
    today = datetime.now().date()
    
    # Total listings
    listings_result = await db.execute(
        select(func.count(ScrapedListing.id))
    )
    total_listings = listings_result.scalar() or 0
    
    # Active opportunities
    opps_result = await db.execute(
        select(func.count(Opportunity.id)).where(
            Opportunity.status.in_(["new", "notified", "interesting"])
        )
    )
    active_opportunities = opps_result.scalar() or 0
    
    # Total purchases and profit
    purchases_result = await db.execute(
        select(
            func.count(Purchase.id),
            func.coalesce(func.sum(Purchase.profit), 0)
        )
    )
    purchases_row = purchases_result.one()
    total_purchases = purchases_row[0] or 0
    total_profit = purchases_row[1] or 0
    
    # Average margin
    margin_result = await db.execute(
        select(func.avg(Opportunity.estimated_margin))
    )
    avg_margin = margin_result.scalar() or 0
    
    # Today's stats
    today_scanned_result = await db.execute(
        select(func.coalesce(func.sum(ScrapeLog.items_found), 0)).where(
            func.date(ScrapeLog.started_at) == today
        )
    )
    today_scanned = today_scanned_result.scalar() or 0
    
    today_opps_result = await db.execute(
        select(func.count(Opportunity.id)).where(
            func.date(Opportunity.created_at) == today
        )
    )
    today_opportunities = today_opps_result.scalar() or 0
    
    return {
        "total_listings": total_listings,
        "active_opportunities": active_opportunities,
        "total_purchases": total_purchases,
        "total_profit": round(total_profit, 2),
        "avg_margin": round(avg_margin, 2),
        "today_scanned": today_scanned,
        "today_opportunities": today_opportunities,
    }


@router.get("/opportunities/timeline")
async def get_opportunities_timeline(
    days: int = Query(30, le=90),
    db: AsyncSession = Depends(get_async_session),
):
    """Get opportunities timeline for chart."""
    start_date = datetime.now() - timedelta(days=days)
    
    result = await db.execute(
        select(
            func.date(Opportunity.created_at),
            func.count(Opportunity.id),
            func.avg(Opportunity.total_score),
            func.avg(Opportunity.estimated_margin)
        ).where(
            Opportunity.created_at >= start_date
        ).group_by(
            func.date(Opportunity.created_at)
        ).order_by(
            func.date(Opportunity.created_at)
        )
    )
    
    timeline = []
    for row in result.all():
        timeline.append({
            "date": str(row[0]),
            "count": row[1],
            "avg_score": round(row[2] or 0, 1),
            "avg_margin": round(row[3] or 0, 2),
        })
    
    return timeline


@router.get("/platforms/comparison")
async def get_platform_comparison(db: AsyncSession = Depends(get_async_session)):
    """Compare Vinted vs Wallapop metrics."""
    platforms = {}
    
    for platform in [Platform.VINTED, Platform.WALLAPOP]:
        # Listings count
        listings_result = await db.execute(
            select(func.count(ScrapedListing.id)).where(
                ScrapedListing.platform == platform
            )
        )
        listings_count = listings_result.scalar() or 0
        
        # Average price
        price_result = await db.execute(
            select(func.avg(ScrapedListing.price)).where(
                and_(
                    ScrapedListing.platform == platform,
                    ScrapedListing.status == ListingStatus.ACTIVE
                )
            )
        )
        avg_price = price_result.scalar() or 0
        
        # Opportunities
        opps_result = await db.execute(
            select(func.count(Opportunity.id))
            .join(ScrapedListing)
            .where(ScrapedListing.platform == platform)
        )
        opps_count = opps_result.scalar() or 0
        
        platforms[platform.value] = {
            "total_listings": listings_count,
            "avg_price": round(avg_price, 2),
            "opportunities_found": opps_count,
        }
    
    return platforms


@router.get("/scraping/logs")
async def get_scraping_logs(
    limit: int = Query(20, le=100),
    db: AsyncSession = Depends(get_async_session),
):
    """Get recent scraping logs."""
    result = await db.execute(
        select(ScrapeLog)
        .order_by(desc(ScrapeLog.started_at))
        .limit(limit)
    )
    logs = result.scalars().all()
    
    return [
        {
            "id": log.id,
            "platform": log.platform.value,
            "search_query": log.search_query,
            "items_found": log.items_found,
            "items_new": log.items_new,
            "duration_seconds": round(log.duration_seconds or 0, 1),
            "success": log.success,
            "started_at": log.started_at.isoformat() if log.started_at else None,
        }
        for log in logs
    ]


@router.get("/profit/evolution")
async def get_profit_evolution(
    days: int = Query(30, le=90),
    db: AsyncSession = Depends(get_async_session),
):
    """Get profit evolution over time."""
    start_date = datetime.now() - timedelta(days=days)
    
    result = await db.execute(
        select(
            func.date(Purchase.sold_at),
            func.sum(Purchase.profit),
            func.count(Purchase.id)
        ).where(
            and_(
                Purchase.sold_at >= start_date,
                Purchase.status == "sold"
            )
        ).group_by(
            func.date(Purchase.sold_at)
        ).order_by(
            func.date(Purchase.sold_at)
        )
    )
    
    evolution = []
    cumulative = 0
    for row in result.all():
        cumulative += row[1] or 0
        evolution.append({
            "date": str(row[0]),
            "daily_profit": round(row[1] or 0, 2),
            "cumulative_profit": round(cumulative, 2),
            "sales_count": row[2],
        })
    
    return evolution
