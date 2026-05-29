from __future__ import annotations

import re
from pathlib import Path

from loguru import logger
from telegram import Update
from telegram.ext import ContextTypes

from src.config import IMAGES_DIR, settings
from src.storage.database import db
from src.storage.models import ContentType, KnowledgeItem, SourcePlatform

_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)


def _detect_platform(url: str) -> SourcePlatform:
    domain = url.lower()
    if "youtube.com" in domain or "youtu.be" in domain:
        return SourcePlatform.YOUTUBE
    if "instagram.com" in domain:
        return SourcePlatform.INSTAGRAM
    if "facebook.com" in domain or "fb.watch" in domain or "fb.com" in domain:
        return SourcePlatform.FACEBOOK
    if "twitter.com" in domain or "x.com" in domain:
        return SourcePlatform.TWITTER
    if "linkedin.com" in domain:
        return SourcePlatform.LINKEDIN
    if "tiktok.com" in domain:
        return SourcePlatform.TIKTOK
    return SourcePlatform.ARTICLE


def _is_authorized(update: Update) -> bool:
    if not settings.authorized_user_id:
        return True
    user = update.effective_user
    return user is not None and user.id == settings.authorized_user_id


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_authorized(update):
        return

    message = update.effective_message
    if message is None:
        return

    text = message.text or message.caption or ""

    urls = _URL_RE.findall(text)

    if urls:
        for url in urls:
            platform = _detect_platform(url)
            item = KnowledgeItem(
                telegram_message_id=message.message_id,
                content_type=ContentType.URL,
                raw_content=url,
                source_platform=platform,
            )
            await db.insert_item(item)
            logger.info("Saved URL item: {} [{}]", url, platform.value)

        remaining_text = text
        for url in urls:
            remaining_text = remaining_text.replace(url, "").strip()
        if remaining_text:
            item = KnowledgeItem(
                telegram_message_id=message.message_id,
                content_type=ContentType.TEXT,
                raw_content=remaining_text,
                extracted_text=remaining_text,
            )
            await db.insert_item(item)

        count = len(urls)
        lang = _detect_language(text)
        if lang == "he":
            await message.reply_text(f"נשמר {count} קישור{'ים' if count > 1 else ''} לדייג'סט הבא.")
        else:
            await message.reply_text(f"Saved {count} link{'s' if count > 1 else ''} for the next digest.")
        return

    if text:
        from src.bot.nlp_router import classify_intent
        intent, response = await classify_intent(text)

        if intent == "content":
            item = KnowledgeItem(
                telegram_message_id=message.message_id,
                content_type=ContentType.TEXT,
                raw_content=text,
                extracted_text=text,
            )
            await db.insert_item(item)
            lang = _detect_language(text)
            if lang == "he":
                await message.reply_text("נשמר לדייג'סט הבא.")
            else:
                await message.reply_text("Saved for the next digest.")
        elif intent == "digest_trigger":
            await message.reply_text(response)
            try:
                from src.processing.pipeline import run_digest_pipeline
                chat_id = update.effective_chat.id  # type: ignore[union-attr]
                await run_digest_pipeline(context.bot, chat_id)
            except Exception as e:
                logger.error("Digest from NLP trigger failed: {}", e)
                await message.reply_text(f"Digest generation failed: {e}")
        else:
            await message.reply_text(response)
        return


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_authorized(update):
        return

    message = update.effective_message
    if message is None or not message.photo:
        return

    photo = message.photo[-1]
    file = await context.bot.get_file(photo.file_id)

    filename = f"{message.message_id}_{photo.file_unique_id}.jpg"
    local_path = IMAGES_DIR / filename
    await file.download_to_drive(str(local_path))

    caption = message.caption or ""
    item = KnowledgeItem(
        telegram_message_id=message.message_id,
        content_type=ContentType.IMAGE,
        raw_content=str(local_path),
        extracted_text=caption,
        extracted_metadata={"file_path": str(local_path), "caption": caption},
    )
    await db.insert_item(item)

    urls = _URL_RE.findall(caption)
    for url in urls:
        platform = _detect_platform(url)
        url_item = KnowledgeItem(
            telegram_message_id=message.message_id,
            content_type=ContentType.URL,
            raw_content=url,
            source_platform=platform,
        )
        await db.insert_item(url_item)

    lang = _detect_language(caption)
    if lang == "he":
        await message.reply_text("תמונה נשמרה לדייג'סט הבא.")
    else:
        await message.reply_text("Image saved for the next digest.")


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_authorized(update):
        return

    message = update.effective_message
    if message is None or not message.document:
        return

    doc = message.document
    if doc.file_size and doc.file_size > 20 * 1024 * 1024:
        await message.reply_text("File too large (max 20MB).")
        return

    file = await context.bot.get_file(doc.file_id)
    ext = Path(doc.file_name or "file").suffix or ".bin"
    filename = f"{message.message_id}_{doc.file_unique_id}{ext}"
    local_path = IMAGES_DIR / filename
    await file.download_to_drive(str(local_path))

    caption = message.caption or ""
    item = KnowledgeItem(
        telegram_message_id=message.message_id,
        content_type=ContentType.IMAGE,
        raw_content=str(local_path),
        extracted_text=caption,
        extracted_metadata={
            "file_path": str(local_path),
            "file_name": doc.file_name or "",
            "mime_type": doc.mime_type or "",
            "caption": caption,
        },
    )
    await db.insert_item(item)
    lang = _detect_language(caption)
    if lang == "he":
        await message.reply_text("קובץ נשמר לדייג'סט הבא.")
    else:
        await message.reply_text("File saved for the next digest.")


async def handle_forwarded(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Catch forwarded messages and store them with all embedded content."""
    if not _is_authorized(update):
        return

    message = update.effective_message
    if message is None:
        return

    text = message.text or message.caption or ""
    if message.photo:
        await handle_photo(update, context)
        return

    urls = _URL_RE.findall(text)
    if urls:
        await handle_message(update, context)
        return

    if text:
        item = KnowledgeItem(
            telegram_message_id=message.message_id,
            content_type=ContentType.FORWARDED,
            raw_content=text,
            extracted_text=text,
            extracted_metadata={
                "forward_origin": str(message.forward_origin) if message.forward_origin else "",
            },
        )
        await db.insert_item(item)
        lang = _detect_language(text)
        if lang == "he":
            await message.reply_text("הודעה מועברת נשמרה לדייג'סט הבא.")
        else:
            await message.reply_text("Forwarded message saved for the next digest.")


def _detect_language(text: str) -> str:
    hebrew_chars = sum(1 for c in text if "\u0590" <= c <= "\u05FF")
    return "he" if hebrew_chars > len(text) * 0.2 else "en"
