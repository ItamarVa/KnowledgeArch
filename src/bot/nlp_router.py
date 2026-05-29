"""Lightweight NLP intent classifier using Gemini Flash-Lite.

Classifies free-form Hebrew/English messages into:
- content: knowledge to be saved
- command: user wants the bot to do something
- question: user is asking about stored knowledge
"""

from __future__ import annotations

from loguru import logger

from src.storage.database import db

_SYSTEM_PROMPT = """\
You are an intent classifier for a personal knowledge management bot.
The user sends messages in Hebrew or English.

Classify each message into exactly one of these intents:
- "content" — the message contains information, a note, idea, or fact to be saved.
- "command" — the user is asking the bot to perform an action (generate digest, show status, change settings, etc.).
- "question" — the user is asking a question about their stored knowledge or the bot itself.

Also generate a short response appropriate to the intent:
- For "command": execute the command and describe what you did (in the same language as the user).
- For "question": answer based on context, or say you'll check (in the same language as the user).
- For "content": leave response empty.

Reply ONLY with valid JSON: {"intent": "...", "response": "..."}
"""


async def classify_intent(text: str) -> tuple[str, str]:
    """Return (intent, response) for a free-form text message."""
    try:
        import google.genai as genai

        from src.config import settings

        client = genai.Client(api_key=settings.gemini_api_key)

        pending_count = await db.count_unprocessed()
        last_batch = await db.get_last_delivered_batch()
        last_digest_info = ""
        if last_batch:
            last_digest_info = f"Last digest was on {last_batch.created_at.strftime('%Y-%m-%d')}."

        context = (
            f"Current bot state: {pending_count} items pending for next digest. "
            f"{last_digest_info}"
        )

        response = client.models.generate_content(
            model=settings.gemini_lite_model,
            contents=f"{context}\n\nUser message: {text}",
            config=genai.types.GenerateContentConfig(
                system_instruction=_SYSTEM_PROMPT,
                temperature=0.1,
                max_output_tokens=300,
            ),
        )

        import json

        raw = response.text or '{"intent": "content", "response": ""}'
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
            raw = raw.rsplit("```", 1)[0]
        result = json.loads(raw)
        intent = result.get("intent", "content")
        bot_response = result.get("response", "")

        if intent == "command" and _is_digest_request(text):
            bot_response = await _handle_digest_command()
            intent = "digest_trigger"

        elif intent == "command" and _is_status_request(text):
            bot_response = await _handle_status_command(text)

        from src.storage.models import Intent as IntentEnum

        intent_enum = IntentEnum(intent) if intent in ("content", "command", "question") else IntentEnum.CONTENT
        await db.log_conversation(text, bot_response, intent_enum)

        return intent, bot_response

    except Exception as e:
        logger.error("NLP classification failed: {}", e)
        return "content", ""


def _is_digest_request(text: str) -> bool:
    triggers = ["דייג'סט", "digest", "תקציר", "summary", "סיכום", "תכין לי", "prepare"]
    lower = text.lower()
    return any(t in lower for t in triggers)


def _is_status_request(text: str) -> bool:
    triggers = ["סטטוס", "status", "כמה פריטים", "how many", "מה נשמר", "what was saved", "ממתינים", "pending"]
    lower = text.lower()
    return any(t in lower for t in triggers)


async def _handle_digest_command() -> str:
    from src.processing.pipeline import run_digest_pipeline

    count = await db.count_unprocessed()
    if count == 0:
        return "אין פריטים ממתינים לדייג'סט. / No items pending for digest."

    return f"מתחיל להכין דייג'סט עבור {count} פריטים... / Preparing digest for {count} items..."


async def _handle_status_command(text: str) -> str:
    count = await db.count_unprocessed()
    last_batch = await db.get_last_delivered_batch()

    hebrew = any("\u0590" <= c <= "\u05FF" for c in text)
    if hebrew:
        msg = f"יש {count} פריטים ממתינים לדייג'סט הבא."
        if last_batch:
            msg += f"\nהדייג'סט האחרון הוכן ב-{last_batch.created_at.strftime('%d/%m/%Y')}."
        return msg

    msg = f"{count} items pending for the next digest."
    if last_batch:
        msg += f"\nLast digest was on {last_batch.created_at.strftime('%Y-%m-%d')}."
    return msg
