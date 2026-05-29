"""Web article extraction via trafilatura."""

from __future__ import annotations

import asyncio

from loguru import logger

from src.storage.models import KnowledgeItem


async def extract_article(item: KnowledgeItem) -> KnowledgeItem:
    url = item.raw_content
    logger.info("Extracting article: {}", url)

    text, metadata = await asyncio.to_thread(_extract_sync, url)

    item.extracted_text = text
    item.extracted_metadata.update(metadata)
    return item


def _extract_sync(url: str) -> tuple[str, dict]:
    import trafilatura

    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        return "", {"url": url, "error": "fetch failed"}

    text = trafilatura.extract(
        downloaded,
        include_comments=False,
        include_tables=True,
        include_links=True,
        output_format="txt",
        favor_precision=True,
    )

    metadata_raw = trafilatura.extract(
        downloaded,
        output_format="json",
        include_comments=False,
        with_metadata=True,
    )

    metadata: dict = {"url": url}
    if metadata_raw:
        import json
        try:
            parsed = json.loads(metadata_raw)
            metadata.update({
                "title": parsed.get("title", ""),
                "author": parsed.get("author", ""),
                "date": parsed.get("date", ""),
                "sitename": parsed.get("sitename", ""),
            })
        except json.JSONDecodeError:
            pass

    return text or "", metadata
