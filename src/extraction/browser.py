"""Playwright headless browser fallback for JS-heavy and login-walled pages.

Takes a screenshot and extracts visible text. If text extraction yields
little, the screenshot is sent to Gemini vision for analysis.
"""

from __future__ import annotations

import asyncio
import uuid

from loguru import logger

from src.config import IMAGES_DIR
from src.storage.models import KnowledgeItem


async def extract_via_browser(item: KnowledgeItem) -> KnowledgeItem:
    url = item.raw_content
    logger.info("Extracting via Playwright browser: {}", url)

    try:
        from playwright.async_api import async_playwright
    except ImportError:
        logger.error("Playwright not installed — run: pip install playwright && playwright install chromium")
        return item

    screenshot_path = IMAGES_DIR / f"screenshot_{uuid.uuid4().hex[:8]}.png"
    page_text = ""

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                viewport={"width": 1280, "height": 900},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/125.0.0.0 Safari/537.36"
                ),
            )
            page = await context.new_page()

            await page.goto(url, wait_until="networkidle", timeout=30000)
            await asyncio.sleep(2)

            page_text = await page.evaluate("() => document.body.innerText")
            await page.screenshot(path=str(screenshot_path), full_page=False)

            title = await page.title()
            item.extracted_metadata.update({
                "url": url,
                "title": title,
                "screenshot": str(screenshot_path),
                "extraction_method": "playwright",
            })

            await browser.close()

    except Exception as e:
        logger.warning("Playwright extraction failed: {}", e)

    if page_text and len(page_text.strip()) > 100:
        item.extracted_text = page_text.strip()[:15000]
    elif screenshot_path.exists():
        vision_text = await _analyze_screenshot(screenshot_path)
        if vision_text:
            item.extracted_text = vision_text
            item.extracted_metadata["extraction_method"] = "gemini_vision"

    return item


async def _analyze_screenshot(screenshot_path) -> str:
    """Use Gemini vision to extract content from a screenshot."""
    try:
        import google.genai as genai

        from src.config import settings

        client = genai.Client(api_key=settings.gemini_api_key)

        image_bytes = screenshot_path.read_bytes()

        response = client.models.generate_content(
            model=settings.gemini_primary_model,
            contents=[
                "Extract all text and meaningful content from this screenshot. "
                "Include any titles, descriptions, posts, comments, or other visible text. "
                "Respond in the language of the content.",
                genai.types.Part.from_bytes(data=image_bytes, mime_type="image/png"),
            ],
        )

        return response.text or ""

    except Exception as e:
        logger.error("Gemini vision analysis failed: {}", e)
        return ""
