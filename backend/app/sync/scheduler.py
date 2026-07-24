"""APScheduler wiring for the daily morning sync."""

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from ..config import Settings
from ..db import get_db
from .runner import run_sync

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None


async def _daily_job(settings: Settings) -> None:
    logger.info("Starting scheduled daily sync")
    try:
        await run_sync(get_db(), settings, mode="daily")
    except Exception:  # noqa: BLE001
        logger.exception("Scheduled daily sync failed")


def start_scheduler(settings: Settings) -> AsyncIOScheduler:
    global _scheduler
    _scheduler = AsyncIOScheduler(timezone=settings.store_timezone)
    _scheduler.add_job(
        _daily_job,
        CronTrigger(hour=settings.sync_hour, minute=settings.sync_minute),
        args=[settings],
        id="daily_sync",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    _scheduler.start()
    logger.info(
        "Scheduler started: daily sync at %02d:%02d %s",
        settings.sync_hour, settings.sync_minute, settings.store_timezone,
    )
    return _scheduler


def shutdown_scheduler() -> None:
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
