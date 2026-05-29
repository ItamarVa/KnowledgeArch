"""Social media content extraction via Jina Reader API.

Works for Twitter/X, Instagram, Facebook, LinkedIn, TikTok, and general URLs
by prepending https://r.jina.ai/ to any URL.
"""

from __future__ import annotations

import httpx
from loguru import logger

from src.storage.models import KnowledgeItem

_JINA_BASE = "https://r.jina.ai/"
_TIMEOUT = 30


async def extract_via_jina(item: KnowledgeItem) -> KnowledgeItem:
    url = item.raw_content
    logger.info("Extracting via Jina Reader: {}", url)

    jina_url = f"{_JINA_BASE}{url}"

    async with httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True) as client:
        response = await client.get(
            jina_url,
            headers={
                "Accept": "text/markdown",
                "X-No-Cache": "true",
            },
        )
        response.raise_for_status()
        text = response.text.strip()

    if text:
        title = ""
        lines = text.split("\n")
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("# "):
                title = stripped[2:].strip()
                break
            if stripped.startswith("Title:"):
                title = stripped[6:].strip()
                break

        item.extracted_text = text
        item.extracted_metadata.update({
            "url": url,
            "title": title,
            "extraction_method": "jina_reader",
        })
        logger.info("Jina Reader extracted {} chars from {}", len(text), url)

    return item
