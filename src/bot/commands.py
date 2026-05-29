from __future__ import annotations

from loguru import logger
from telegram import Update
from telegram.ext import ContextTypes

from src.bot.handlers import _is_authorized
from src.storage.database import db


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_authorized(update):
        return
    await update.message.reply_text(  # type: ignore[union-attr]
        "Welcome to KnowledgeArch!\n\n"
        "Send me links, articles, images, or text — I'll save everything and prepare "
        "a consolidated digest for you twice a week.\n\n"
        "You can also talk to me naturally in Hebrew or English.\n\n"
        "Commands:\n"
        "/digest — Generate a digest now\n"
        "/status — Show pending items\n"
        "/schedule — View digest schedule\n"
    )


async def cmd_digest(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_authorized(update):
        return

    count = await db.count_unprocessed()
    if count == 0:
        await update.message.reply_text("No items pending for digest.")  # type: ignore[union-attr]
        return

    await update.message.reply_text(  # type: ignore[union-attr]
        f"Preparing digest for {count} items... This may take a few minutes."
    )

    try:
        from src.processing.pipeline import run_digest_pipeline

        chat_id = update.effective_chat.id  # type: ignore[union-attr]
        await run_digest_pipeline(context.bot, chat_id)
    except Exception as e:
        logger.error("Digest generation failed: {}", e)
        await update.message.reply_text(f"Digest generation failed: {e}")  # type: ignore[union-attr]


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_authorized(update):
        return

    count = await db.count_unprocessed()
    last_batch = await db.get_last_delivered_batch()

    msg = f"Pending items: {count}"
    if last_batch:
        msg += f"\nLast digest: {last_batch.created_at.strftime('%Y-%m-%d %H:%M')}"
    else:
        msg += "\nNo digests generated yet."

    from src.config import settings

    msg += f"\nDigest schedule: {settings.digest_days} at {settings.digest_hour}"
    await update.message.reply_text(msg)  # type: ignore[union-attr]


async def cmd_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_authorized(update):
        return

    from src.config import settings

    await update.message.reply_text(  # type: ignore[union-attr]
        f"Current digest schedule:\n"
        f"Days: {settings.digest_days}\n"
        f"Time: {settings.digest_hour}\n\n"
        f"To change, update DIGEST_DAYS and DIGEST_HOUR in .env and restart."
    )
