"""
ResellingAgent - Scheduler
Manages periodic scraping and analysis tasks using APScheduler.
"""

import asyncio
from datetime import datetime
from typing import Optional
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from loguru import logger

from config.settings import settings
from config.constants import DAILY_SUMMARY_TIME


class TaskScheduler:
    """
    Manages all scheduled tasks:
    - High-demand scraping (every 10-15 min)
    - Medium-demand scraping (every 30-60 min)
    - Low-demand scraping (every 1-2 hours)
    - Daily price reference update (nightly)
    - Daily summary notification (9:30 AM)
    - Status check of active listings
    """
    
    def __init__(self):
        self.scheduler = AsyncIOScheduler(
            timezone="Europe/Madrid",
            job_defaults={
                "coalesce": True,
                "max_instances": 1,
                "misfire_grace_time": 60,
            }
        )
        self._is_running = False
        self._tasks = {}
    
    def add_scraping_job(self, job_id: str, func, interval_seconds: int, **kwargs):
        """Add a scraping job with specified interval."""
        trigger = IntervalTrigger(seconds=interval_seconds)
        job = self.scheduler.add_job(
            func,
            trigger=trigger,
            id=job_id,
            name=job_id,
            replace_existing=True,
            kwargs=kwargs,
        )
        self._tasks[job_id] = job
        logger.info(f"Scheduled job '{job_id}' every {interval_seconds}s")
        return job
    
    def add_daily_job(self, job_id: str, func, hour: int, minute: int, **kwargs):
        """Add a daily job at specific time."""
        trigger = CronTrigger(hour=hour, minute=minute)
        job = self.scheduler.add_job(
            func,
            trigger=trigger,
            id=job_id,
            name=job_id,
            replace_existing=True,
            kwargs=kwargs,
        )
        self._tasks[job_id] = job
        logger.info(f"Scheduled daily job '{job_id}' at {hour:02d}:{minute:02d}")
        return job
    
    def setup_default_jobs(self, scraping_func, analysis_func, summary_func, 
                          status_check_func, price_update_func):
        """
        Set up all default scheduled jobs based on configuration.
        """
        # High-demand categories (electronics, videogames) - every 10 min
        self.add_scraping_job(
            "scrape_high_demand",
            scraping_func,
            settings.scrape_interval_high_demand,
            demand_level="high"
        )
        
        # Medium-demand categories (sneakers, fashion) - every 30 min
        self.add_scraping_job(
            "scrape_medium_demand",
            scraping_func,
            settings.scrape_interval_medium_demand,
            demand_level="medium"
        )
        
        # Low-demand categories (LEGO, collectibles) - every 1 hour
        self.add_scraping_job(
            "scrape_low_demand",
            scraping_func,
            settings.scrape_interval_low_demand,
            demand_level="low"
        )
        
        # Analysis pipeline - every 5 min (processes new scraped items)
        self.add_scraping_job(
            "analyze_new_items",
            analysis_func,
            300,  # 5 minutes
        )
        
        # Check status of active listings - every 30 min
        self.add_scraping_job(
            "check_listing_status",
            status_check_func,
            1800,  # 30 minutes
        )
        
        # Daily price reference update - at 3:00 AM
        self.add_daily_job(
            "update_market_prices",
            price_update_func,
            hour=3, minute=0,
        )
        
        # Daily summary - at 9:30 AM
        summary_parts = DAILY_SUMMARY_TIME.split(":")
        self.add_daily_job(
            "daily_summary",
            summary_func,
            hour=int(summary_parts[0]),
            minute=int(summary_parts[1]),
        )
        
        logger.info("All default jobs scheduled")
    
    def remove_job(self, job_id: str):
        """Remove a scheduled job."""
        if job_id in self._tasks:
            self.scheduler.remove_job(job_id)
            del self._tasks[job_id]
            logger.info(f"Removed job '{job_id}'")
    
    def pause_job(self, job_id: str):
        """Pause a scheduled job."""
        if job_id in self._tasks:
            self.scheduler.pause_job(job_id)
            logger.info(f"Paused job '{job_id}'")
    
    def resume_job(self, job_id: str):
        """Resume a paused job."""
        if job_id in self._tasks:
            self.scheduler.resume_job(job_id)
            logger.info(f"Resumed job '{job_id}'")
    
    async def start(self):
        """Start the scheduler."""
        if not self._is_running:
            self.scheduler.start()
            self._is_running = True
            logger.info("Scheduler started")
    
    async def stop(self):
        """Stop the scheduler."""
        if self._is_running:
            self.scheduler.shutdown(wait=False)
            self._is_running = False
            logger.info("Scheduler stopped")
    
    def get_job_status(self) -> list:
        """Get status of all scheduled jobs."""
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run": job.next_run_time.isoformat() if job.next_run_time else None,
                "trigger": str(job.trigger),
                "pending": job.pending,
            })
        return jobs
    
    @property
    def is_running(self) -> bool:
        return self._is_running


# Singleton instance
scheduler = TaskScheduler()
