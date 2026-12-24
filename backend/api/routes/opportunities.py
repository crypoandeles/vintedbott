"""
ResellingAgent - Opportunities API Routes
"""

from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc
from pydantic import BaseModel

from database.connection import get_async_session
from database.models import Opportunity, ScrapedListing, OpportunityStatus

router = APIRouter()


class OpportunityResponse(BaseModel):
    id: int
    total_score: float
    estimated_margin: float
    estimated_market_price: float
    purchase_price: float
    estimated_days_to_sell: float
    status: str
    notification_level: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True


@router.get("/", response_model=List[OpportunityResponse])
async def get_opportunities(
    status: Optional[str] = Query(None),
    min_score: Optional[float] = Query(None),
    min_margin: Optional[float] = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_async_session),
):
    """Get list of opportunities with optional filters."""
    query = select(Opportunity)
    
    if status:
        query = query.where(Opportunity.status == OpportunityStatus(status))
    if min_score:
        query = query.where(Opportunity.total_score >= min_score)
    if min_margin:
        query = query.where(Opportunity.estimated_margin >= min_margin)
    
    query = query.order_by(desc(Opportunity.total_score)).offset(offset).limit(limit)
    
    result = await db.execute(query)
    opportunities = result.scalars().all()
    
    return opportunities


@router.get("/{opportunity_id}")
async def get_opportunity(
    opportunity_id: int,
    db: AsyncSession = Depends(get_async_session),
):
    """Get details of a specific opportunity."""
    result = await db.execute(
        select(Opportunity).where(Opportunity.id == opportunity_id)
    )
    opportunity = result.scalar_one_or_none()
    
    if not opportunity:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    
    # Get associated listing
    listing = await db.get(ScrapedListing, opportunity.listing_id)
    
    return {
        "opportunity": opportunity,
        "listing": listing,
    }


@router.get("/stats/summary")
async def get_opportunity_stats(db: AsyncSession = Depends(get_async_session)):
    """Get opportunity statistics."""
    from sqlalchemy import func
    
    # Total opportunities
    total_result = await db.execute(select(func.count(Opportunity.id)))
    total = total_result.scalar() or 0
    
    # By status
    status_result = await db.execute(
        select(Opportunity.status, func.count(Opportunity.id))
        .group_by(Opportunity.status)
    )
    by_status = {str(row[0].value): row[1] for row in status_result.all()}
    
    # Average margin
    margin_result = await db.execute(
        select(func.avg(Opportunity.estimated_margin))
    )
    avg_margin = margin_result.scalar() or 0
    
    return {
        "total": total,
        "by_status": by_status,
        "average_margin": round(avg_margin, 2),
    }
