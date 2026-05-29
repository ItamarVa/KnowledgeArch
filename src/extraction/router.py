"""URL classifier and extraction router with three-layer fallback chain.

Layer 1: Direct extractors (yt-dlp, trafilatura) — free, local, fastest
Layer 2: Jina Reader API — free, handles social media
Layer 3: Playwright headless browser — ultimate fallback
"""

from __future__ import annotations

from loguru import logger

from src.storage.models import ItemStatus, KnowledgeItem, SourcePlatform


async def extract_content(item: KnowledgeItem) -> KnowledgeItem:
    """Route extraction based on platform, with fallback chain."""
    url = item.raw_content
    platform = item.source_platform
    logger.info("Extracting content from {} [{}]", url, platform.value)

    try:
        if platform == SourcePlatform.YOUTUBE:
            return await _try_chain(item, [_extract_youtube, _extract_jina, _extract_browser])

        if platform in (
            SourcePlatform.TWITTER,
            SourcePlatform.INSTAGRAM,
            SourcePlatform.FACEBOOK,
            SourcePlatform.LINKEDIN,
            SourcePlatform.TIKTOK,
        ):
            return await _try_chain(item, [_extract_jina, _extract_browser])

        return await _try_chain(item, [_extract_article, _extract_jina, _extract_browser])

    except Exception as e:
        logger.error("All extraction methods failed for {}: {}", url, e)
        item.status = ItemStatus.FAILED
        return item


async def _try_chain(item: KnowledgeItem, extractors: list) -> KnowledgeItem:
    """Try each extractor in order; return on first success."""
    for extractor in extractors:
        try:
            result = await extractor(item)
            if result.extracted_text and len(result.extracted_text.strip()) > 50:
                result.status = ItemStatus.EXTRACTED
                logger.info("Extraction succeeded via {}", extractor.__name__)
                return result
        except Exception as e:
            logger.warning("Extractor {} failed: {}", extractor.__name__, e)
            continue

    logger.warning("All extractors returned insufficient content for {}", item.raw_content)
    item.status = ItemStatus.FAILED
    return item


async def _extract_youtube(item: KnowledgeItem) -> KnowledgeItem:
    from src.extraction.youtube import extract_youtube
    return await extract_youtube(item)


async def _extract_article(item: KnowledgeItem) -> KnowledgeItem:
    from src.extraction.article import extract_article
    return await extract_article(item)


async def _extract_jina(item: KnowledgeItem) -> KnowledgeItem:
    from src.extraction.social import extract_via_jina
    return await extract_via_jina(item)


async def _extract_browser(item: KnowledgeItem) -> KnowledgeItem:
    from src.extraction.browser import extract_via_browser
    return await extract_via_browser(item)
