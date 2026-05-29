"""APScheduler-based digest scheduling.

Runs the digest pipeline automatically on configured days and times.
"""

from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger
from telegram.ext import Application

from src.config import settings

_scheduler: AsyncIOScheduler | None = None

DAY_MAP = {
    "sunday": "sun",
    "monday": "mon",
    "tuesday": "tue",
    "wednesday": "wed",
    "thursday": "thu",
    "friday": "fri",
    "saturday": "sat",
    "sun": "sun",
    "mon": "mon",
    "tue": "tue",
    "wed": "wed",
    "thu": "thu",
    "fri": "fri",
    "sat": "sat",
}


def start_scheduler(app: Application) -> None:
    """Configure and start the digest scheduler."""
    global _scheduler

    cron_days = []
    for day in settings.digest_day_list:
        mapped = DAY_MAP.get(day.lower())
        if mapped:
            cron_days.append(mapped)
        else:
            logger.warning("Unknown day in DIGEST_DAYS: {}", day)

    if not cron_days:
        logger.warning("No valid digest days configured — scheduler not started")
        return

    day_of_week = ",".join(cron_days)
    hour = settings.digest_hour_int
    minute = settings.digest_minute_int

    _scheduler = AsyncIOScheduler()

    _scheduler.add_job(
        _run_scheduled_digest,
        trigger=CronTrigger(day_of_week=day_of_week, hour=hour, minute=minute),
        args=[app],
        id="digest_job",
        name="Scheduled Digest",
        replace_existing=True,
    )

    _scheduler.start()
    logger.info(
        "Scheduler started — digests on {} at {:02d}:{:02d}",
        day_of_week, hour, minute,
    )


async def _run_scheduled_digest(app: Application) -> None:
    """Triggered by APScheduler to run the digest pipeline."""
    from src.processing.pipeline import run_digest_pipeline
    from src.storage.database import db

    count = await db.count_unprocessed()
    if count == 0:
        logger.info("Scheduled digest skipped — no pending items")
        return

    logger.info("Scheduled digest starting for {} items", count)

    chat_id = settings.authorized_user_id
    if not chat_id:
        logger.error("Cannot run scheduled digest — AUTHORIZED_USER_ID not set")
        return

    try:
        await run_digest_pipeline(app.bot, chat_id)
    except Exception as e:
        logger.error("Scheduled digest failed: {}", e)
        try:
            await app.bot.send_message(
                chat_id,
                f"Scheduled digest failed: {e}\n\nUse /digest to retry manually.",
            )
        except Exception:
            pass
