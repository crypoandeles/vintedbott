"""
ResellingAgent - Products API Routes
"""

from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from pydantic import BaseModel

from database.connection import get_async_session
from database.models import MonitoredProduct, ProductCategory, DemandLevel

router = APIRouter()


class ProductCreate(BaseModel):
    name: str
    category: str
    demand_level: str
    search_terms: List[str]
    reference_price_new: Optional[float] = None


class ProductResponse(BaseModel):
    id: int
    name: str
    category: str
    demand_level: str
    search_terms: list
    reference_price_new: Optional[float]
    reference_price_used_avg: Optional[float]
    avg_days_to_sell: Optional[float]
    demand_ratio: Optional[float]
    enabled: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


@router.get("/", response_model=List[ProductResponse])
async def get_products(
    category: Optional[str] = Query(None),
    enabled_only: bool = Query(True),
    db: AsyncSession = Depends(get_async_session),
):
    """Get list of monitored products."""
    query = select(MonitoredProduct)
    
    if category:
        query = query.where(MonitoredProduct.category == ProductCategory(category))
    if enabled_only:
        query = query.where(MonitoredProduct.enabled == True)
    
    query = query.order_by(MonitoredProduct.name)
    
    result = await db.execute(query)
    products = result.scalars().all()
    
    return products


@router.post("/", response_model=ProductResponse)
async def create_product(
    product: ProductCreate,
    db: AsyncSession = Depends(get_async_session),
):
    """Add a new product to monitor."""
    new_product = MonitoredProduct(
        name=product.name,
        category=ProductCategory(product.category),
        demand_level=DemandLevel(product.demand_level),
        search_terms=product.search_terms,
        reference_price_new=product.reference_price_new,
        enabled=True,
        added_by_user=True,
    )
    
    db.add(new_product)
    await db.commit()
    await db.refresh(new_product)
    
    return new_product


@router.put("/{product_id}/toggle")
async def toggle_product(
    product_id: int,
    db: AsyncSession = Depends(get_async_session),
):
    """Enable or disable a product."""
    product = await db.get(MonitoredProduct, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    product.enabled = not product.enabled
    await db.commit()
    
    return {"id": product_id, "enabled": product.enabled}


@router.delete("/{product_id}")
async def delete_product(
    product_id: int,
    db: AsyncSession = Depends(get_async_session),
):
    """Delete a monitored product."""
    product = await db.get(MonitoredProduct, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    await db.delete(product)
    await db.commit()
    
    return {"status": "deleted", "id": product_id}
