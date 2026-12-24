"""
ResellingAgent - Configuration API Routes
"""

from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel

from database.connection import get_async_session
from database.models import SystemConfig
from config.settings import settings
from core.orchestrator import orchestrator
from scheduler.scheduler import scheduler

router = APIRouter()


class ConfigUpdate(BaseModel):
    key: str
    value: Any


@router.get("/")
async def get_config(db: AsyncSession = Depends(get_async_session)):
    """Get current system configuration."""
    # Get runtime config from database
    result = await db.execute(select(SystemConfig))
    db_configs = result.scalars().all()
    
    runtime_config = {cfg.key: cfg.value for cfg in db_configs}
    
    # Merge with default settings
    return {
        "runtime": runtime_config,
        "defaults": {
            "min_profit_eur": settings.min_profit_eur,
            "packaging_cost_eur": settings.packaging_cost_eur,
            "score_notify_min": settings.score_notify_min,
            "score_urgent": settings.score_urgent,
            "score_auto_buy": settings.score_auto_buy,
            "auto_buy_max_amount": settings.auto_buy_max_amount,
            "auto_buy_weekly_limit": settings.auto_buy_weekly_limit,
            "scrape_interval_high_demand": settings.scrape_interval_high_demand,
            "scrape_interval_medium_demand": settings.scrape_interval_medium_demand,
            "scrape_interval_low_demand": settings.scrape_interval_low_demand,
        }
    }


@router.put("/")
async def update_config(
    config: ConfigUpdate,
    db: AsyncSession = Depends(get_async_session),
):
    """Update a configuration value."""
    # Check if config exists
    result = await db.execute(
        select(SystemConfig).where(SystemConfig.key == config.key)
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        existing.value = str(config.value)
    else:
        new_config = SystemConfig(
            key=config.key,
            value=str(config.value),
        )
        db.add(new_config)
    
    await db.commit()
    return {"status": "updated", "key": config.key}


@router.get("/system/status")
async def get_system_status():
    """Get system component status."""
    return {
        "orchestrator": await orchestrator.get_system_status(),
        "scheduler": {
            "is_running": scheduler.is_running,
            "jobs": scheduler.get_job_status(),
        },
    }


@router.post("/system/pause-scraping")
async def pause_scraping():
    """Pause all scraping jobs."""
    for job_id in ["scrape_high_demand", "scrape_medium_demand", "scrape_low_demand"]:
        scheduler.pause_job(job_id)
    return {"status": "paused"}


@router.post("/system/resume-scraping")
async def resume_scraping():
    """Resume all scraping jobs."""
    for job_id in ["scrape_high_demand", "scrape_medium_demand", "scrape_low_demand"]:
        scheduler.resume_job(job_id)
    return {"status": "resumed"}
