import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import db
from .config import get_settings
from .routers import admin, metrics
from .sync.scheduler import shutdown_scheduler, start_scheduler

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    await db.connect()
    logger.info("Connected to MongoDB")
    scheduler = None
    if settings.shopify_access_token:
        scheduler = start_scheduler(settings)
    else:
        logger.warning("SHOPIFY_ACCESS_TOKEN not set; scheduler disabled")
    yield
    shutdown_scheduler()
    await db.close()


app = FastAPI(title="SaaS Analytics Dashboard API", lifespan=lifespan)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(metrics.router)
app.include_router(admin.router)


@app.get("/health")
async def health():
    try:
        await db.get_db().command("ping")
        return {"status": "ok", "db": "up"}
    except Exception as exc:  # noqa: BLE001
        return {"status": "degraded", "db": "down", "error": str(exc)}
