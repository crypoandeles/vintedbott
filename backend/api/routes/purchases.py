"""
ResellingAgent - Purchases API Routes
"""

from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from pydantic import BaseModel

from database.connection import get_async_session
from database.models import Purchase, PurchaseStatus

router = APIRouter()


class PurchaseResponse(BaseModel):
    id: int
    purchase_price: float
    is_automatic: bool
    status: str
    sale_price: Optional[float]
    profit: Optional[float]
    created_at: datetime
    sold_at: Optional[datetime]
    
    class Config:
        from_attributes = True


@router.get("/", response_model=List[PurchaseResponse])
async def get_purchases(
    status: Optional[str] = Query(None),
    automatic_only: Optional[bool] = Query(None),
    limit: int = Query(50, le=200),
    db: AsyncSession = Depends(get_async_session),
):
    """Get list of purchases."""
    query = select(Purchase)
    
    if status:
        query = query.where(Purchase.status == PurchaseStatus(status))
    if automatic_only is not None:
        query = query.where(Purchase.is_automatic == automatic_only)
    
    query = query.order_by(desc(Purchase.created_at)).limit(limit)
    
    result = await db.execute(query)
    purchases = result.scalars().all()
    
    return purchases


@router.get("/stats")
async def get_purchase_stats(db: AsyncSession = Depends(get_async_session)):
    """Get purchase statistics."""
    # Total purchases
    total_result = await db.execute(select(func.count(Purchase.id)))
    total = total_result.scalar() or 0
    
    # Total profit
    profit_result = await db.execute(
        select(func.sum(Purchase.profit)).where(Purchase.status == PurchaseStatus.SOLD)
    )
    total_profit = profit_result.scalar() or 0
    
    # By status
    status_result = await db.execute(
        select(Purchase.status, func.count(Purchase.id))
        .group_by(Purchase.status)
    )
    by_status = {str(row[0].value): row[1] for row in status_result.all()}
    
    # Average profit per sale
    avg_profit_result = await db.execute(
        select(func.avg(Purchase.profit)).where(Purchase.status == PurchaseStatus.SOLD)
    )
    avg_profit = avg_profit_result.scalar() or 0
    
    return {
        "total_purchases": total,
        "total_profit": round(total_profit, 2),
        "average_profit": round(avg_profit, 2),
        "by_status": by_status,
    }


@router.put("/{purchase_id}/status/{new_status}")
async def update_purchase_status(
    purchase_id: int,
    new_status: str,
    db: AsyncSession = Depends(get_async_session),
):
    """Update purchase status."""
    purchase = await db.get(Purchase, purchase_id)
    if not purchase:
        raise HTTPException(status_code=404, detail="Purchase not found")
    
    try:
        purchase.status = PurchaseStatus(new_status)
        
        # Update timestamps based on status
        if new_status == "received":
            purchase.received_at = datetime.now()
        elif new_status == "listed_for_sale":
            purchase.listed_at = datetime.now()
        elif new_status == "sold":
            purchase.sold_at = datetime.now()
        
        await db.commit()
        
        return {"id": purchase_id, "status": new_status}
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid status: {new_status}")
