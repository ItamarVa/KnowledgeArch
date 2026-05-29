"""Image analysis via Gemini multimodal."""

from __future__ import annotations

from pathlib import Path

from loguru import logger

from src.storage.models import KnowledgeItem


async def analyze_image(item: KnowledgeItem) -> KnowledgeItem:
    """Analyze an image using Gemini vision to extract text and description."""
    file_path = Path(item.raw_content)
    if not file_path.exists():
        logger.warning("Image file not found: {}", file_path)
        return item

    logger.info("Analyzing image: {}", file_path)

    try:
        import google.genai as genai

        from src.config import settings

        client = genai.Client(api_key=settings.gemini_api_key)

        image_bytes = file_path.read_bytes()
        mime = _guess_mime(file_path)

        caption = item.extracted_text or ""
        prompt = (
            "Analyze this image thoroughly. Extract:\n"
            "1. All visible text (OCR)\n"
            "2. A description of the image content\n"
            "3. Key information, data, or insights visible\n"
            "Respond in the language of the text in the image. "
            "If there's no text, respond in English."
        )
        if caption:
            prompt += f"\n\nCaption provided by user: {caption}"

        response = client.models.generate_content(
            model=settings.gemini_primary_model,
            contents=[
                prompt,
                genai.types.Part.from_bytes(data=image_bytes, mime_type=mime),
            ],
        )

        analysis = response.text or ""
        if analysis:
            existing = item.extracted_text
            item.extracted_text = f"{existing}\n\n{analysis}".strip() if existing else analysis
            item.extracted_metadata["image_analysis"] = analysis[:500]

        logger.info("Image analysis complete ({} chars)", len(analysis))

    except Exception as e:
        logger.error("Image analysis failed: {}", e)

    return item


def _guess_mime(path: Path) -> str:
    suffix = path.suffix.lower()
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
        ".heic": "image/heic",
        ".pdf": "application/pdf",
    }.get(suffix, "application/octet-stream")
