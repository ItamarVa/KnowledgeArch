from __future__ import annotations

import asyncio
import sys

from loguru import logger
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
)

from src.bot.commands import cmd_digest, cmd_schedule, cmd_start, cmd_status
from src.bot.handlers import handle_document, handle_forwarded, handle_message, handle_photo
from src.config import settings
from src.storage.database import db

logger.remove()
logger.add(sys.stderr, level="INFO", format="{time:HH:mm:ss} | {level:<7} | {message}")
logger.add("data/knowledgearch.log", rotation="5 MB", retention="7 days", level="DEBUG")


async def post_init(app: Application) -> None:
    await db.connect()
    logger.info("Bot started — polling for messages")

    from src.scheduler import start_scheduler
    start_scheduler(app)


async def post_shutdown(app: Application) -> None:
    await db.close()
    logger.info("Bot shut down")


def main() -> None:
    app = (
        Application.builder()
        .token(settings.telegram_bot_token)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("digest", cmd_digest))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("schedule", cmd_schedule))

    app.add_handler(MessageHandler(filters.FORWARDED, handle_forwarded), group=0)
    app.add_handler(MessageHandler(filters.PHOTO & ~filters.FORWARDED, handle_photo), group=1)
    app.add_handler(MessageHandler(filters.Document.ALL & ~filters.FORWARDED, handle_document), group=1)
    app.add_handler(MessageHandler(
        (filters.TEXT | filters.CAPTION) & ~filters.COMMAND & ~filters.FORWARDED,
        handle_message,
    ), group=1)

    logger.info("Starting KnowledgeArch bot...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
