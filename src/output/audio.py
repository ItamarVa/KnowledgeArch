"""Audio podcast generation using Podcastfy (NotebookLM alternative)."""

from __future__ import annotations

import uuid
from pathlib import Path

from loguru import logger

from src.config import AUDIO_DIR, settings


async def generate_audio(digest_text: str) -> str | None:
    """Generate a podcast-style audio file from the digest text.

    Returns the path to the generated audio file, or None on failure.
    """
    if not digest_text or len(digest_text.strip()) < 100:
        logger.info("Digest too short for audio generation")
        return None

    try:
        import asyncio

        audio_path = await asyncio.to_thread(_generate_sync, digest_text)
        return audio_path
    except ImportError:
        logger.warning("podcastfy not installed — skipping audio generation")
        return None
    except Exception as e:
        logger.error("Audio generation failed: {}", e)
        return None


def _generate_sync(digest_text: str) -> str | None:
    """Synchronous podcastfy generation (runs in thread)."""
    try:
        from podcastfy.client import generate_podcast

        hebrew_ratio = sum(1 for c in digest_text if "\u0590" <= c <= "\u05FF") / max(len(digest_text), 1)
        is_hebrew = hebrew_ratio > 0.2

        conversation_config = {
            "roles_person1": "Knowledge Analyst",
            "roles_person2": "Curious Learner",
            "podcast_name": "KnowledgeArch Digest",
            "podcast_tagline": "Your weekly knowledge summary",
            "creativity": 0.7,
            "output_language": "Hebrew" if is_hebrew else "English",
        }

        output_file = str(AUDIO_DIR / f"digest_{uuid.uuid4().hex[:8]}.mp3")

        audio_file = generate_podcast(
            text=digest_text[:8000],
            tts_model="geminimulti",
            conversation_config=conversation_config,
        )

        if audio_file and Path(audio_file).exists():
            final_path = Path(output_file)
            Path(audio_file).rename(final_path)
            logger.info("Audio podcast generated: {}", final_path)
            return str(final_path)

        return None

    except Exception as e:
        logger.error("Podcastfy generation error: {}", e)
        return _fallback_tts(digest_text)


def _fallback_tts(text: str) -> str | None:
    """Fallback: use Google Gemini TTS directly if podcastfy fails."""
    try:
        import google.genai as genai

        client = genai.Client(api_key=settings.gemini_api_key)

        summary = text[:3000]

        response = client.models.generate_content(
            model=settings.gemini_primary_model,
            contents=(
                "Create a concise spoken summary (2-3 minutes when read aloud) "
                "of the following digest. Write it as a natural monologue, "
                "as if explaining to a colleague. Use the same language as the content.\n\n"
                + summary
            ),
            config=genai.types.GenerateContentConfig(
                temperature=0.5,
                max_output_tokens=2000,
            ),
        )

        spoken_text = response.text or ""
        if not spoken_text:
            return None

        output_path = str(AUDIO_DIR / f"digest_tts_{uuid.uuid4().hex[:8]}.txt")
        Path(output_path).write_text(spoken_text, encoding="utf-8")
        logger.info("Fallback: saved spoken summary text to {}", output_path)
        return None

    except Exception as e:
        logger.error("Fallback TTS failed: {}", e)
        return None
