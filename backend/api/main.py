"""
ResellingAgent - FastAPI Application
Main API server providing endpoints for the dashboard and external integrations.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from config.settings import settings
from database.connection import init_db, close_db
from core.orchestrator import orchestrator
from scheduler.scheduler import scheduler
from notifications.telegram_bot import telegram_notifier
from .routes import opportunities, products, purchases, analytics, config as config_routes


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown events."""
    # Startup
    logger.info("🚀 Starting ResellingAgent API...")
    
    # Initialize database
    await init_db()
    logger.info("✅ Database initialized")
    
    # Initialize orchestrator
    await orchestrator.initialize()
    await orchestrator.start_scrapers()
    logger.info("✅ Orchestrator initialized and scrapers started")
    
    # Setup scheduler jobs
    scheduler.setup_default_jobs(
        scraping_func=orchestrator.run_scraping_cycle,
        analysis_func=orchestrator.run_analysis_cycle,
        summary_func=orchestrator.send_daily_summary,
        status_check_func=orchestrator.check_active_listings_status,
        price_update_func=orchestrator.update_market_prices,
    )
    await scheduler.start()
    logger.info("✅ Scheduler started")
    
    # Start Telegram bot
    await telegram_notifier.start_bot()
    logger.info("✅ Telegram bot started")
    
    logger.info("🎉 ResellingAgent is ready!")
    
    yield
    
    # Shutdown
    logger.info("🛑 Shutting down ResellingAgent...")
    await telegram_notifier.stop_bot()
    await scheduler.stop()
    await orchestrator.stop_scrapers()
    await close_db()
    logger.info("✅ Shutdown complete")


# Create FastAPI app
app = FastAPI(
    title="ResellingAgent API",
    description="Automated reselling agent for Vinted and Wallapop",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routes
app.include_router(opportunities.router, prefix="/api/opportunities", tags=["Opportunities"])
app.include_router(products.router, prefix="/api/products", tags=["Products"])
app.include_router(purchases.router, prefix="/api/purchases", tags=["Purchases"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["Analytics"])
app.include_router(config_routes.router, prefix="/api/config", tags=["Configuration"])


# ==========================================
# ROOT ENDPOINTS
# ==========================================

@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "ResellingAgent API",
        "version": "1.0.0",
        "status": "running",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    status = await orchestrator.get_system_status()
    return {
        "status": "healthy" if status["is_initialized"] else "initializing",
        "components": status,
    }


@app.get("/metrics")
async def metrics():
    """System metrics endpoint."""
    return {
        "scheduler_jobs": scheduler.get_job_status(),
        "system_status": await orchestrator.get_system_status(),
    }


# ==========================================
# MANUAL TRIGGER ENDPOINTS (for testing)
# ==========================================

@app.post("/trigger/scrape/{demand_level}")
async def trigger_scrape(demand_level: str):
    """Manually trigger a scraping cycle."""
    if demand_level not in ["high", "medium", "low"]:
        return {"error": "Invalid demand level. Use: high, medium, low"}
    
    await orchestrator.run_scraping_cycle(demand_level)
    return {"status": "completed", "demand_level": demand_level}


@app.post("/trigger/analyze")
async def trigger_analyze():
    """Manually trigger analysis cycle."""
    await orchestrator.run_analysis_cycle()
    return {"status": "completed"}


@app.post("/trigger/check-status")
async def trigger_check_status():
    """Manually trigger status check."""
    await orchestrator.check_active_listings_status()
    return {"status": "completed"}


@app.post("/trigger/summary")
async def trigger_summary():
    """Manually trigger daily summary."""
    await orchestrator.send_daily_summary()
    return {"status": "completed"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
    )
