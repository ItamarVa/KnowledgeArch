"""LangGraph digest processing pipeline.

Orchestrates: extraction → analysis → research → cross-reference →
relevance → classification → consolidation → output delivery.
"""

from __future__ import annotations

import asyncio
import datetime as dt
from pathlib import Path
from typing import Any, TypedDict

from loguru import logger
from telegram import Bot

from src.config import AUDIO_DIR
from src.storage.database import db
from src.storage.models import BatchStatus, ContentType, ItemStatus, KnowledgeItem


class PipelineState(TypedDict, total=False):
    items: list[KnowledgeItem]
    analyses: list[dict[str, Any]]
    research: dict[str, Any]
    cross_refs: dict[str, Any]
    classified: list[dict[str, Any]]
    digest_text: str
    audio_path: str
    batch_id: int


async def run_digest_pipeline(bot: Bot, chat_id: int) -> None:
    """Run the full digest pipeline and deliver results via Telegram."""
    logger.info("Starting digest pipeline")

    items = await db.get_unprocessed_items()
    if not items:
        await bot.send_message(chat_id, "No items to process.")
        return

    batch_id = await db.create_batch()

    for item in items:
        await db.update_item(item.id, batch_id=batch_id)  # type: ignore[arg-type]

    await db.update_batch(batch_id, status=BatchStatus.PROCESSING)

    try:
        state = PipelineState(items=items, batch_id=batch_id)

        state = await _step_extract(state)
        state = await _step_analyze(state)
        state = await _step_research(state)
        state = await _step_crossref(state)
        state = await _step_classify(state)
        state = await _step_consolidate(state)
        state = await _step_audio(state)

        await _deliver(bot, chat_id, state)

        await db.update_batch(
            batch_id,
            status=BatchStatus.DELIVERED,
            digest_text=state.get("digest_text", ""),
            audio_path=state.get("audio_path", ""),
            end_date=dt.datetime.utcnow(),
        )

        for item in items:
            await db.update_item(item.id, status=ItemStatus.PROCESSED)  # type: ignore[arg-type]

        logger.info("Digest pipeline completed successfully")

    except Exception as e:
        logger.error("Pipeline failed: {}", e)
        await bot.send_message(chat_id, f"Digest generation failed: {e}")
        await db.update_batch(batch_id, status=BatchStatus.COLLECTING)


async def _step_extract(state: PipelineState) -> PipelineState:
    """Extract content from all pending URL items."""
    from src.extraction.image import analyze_image
    from src.extraction.router import extract_content

    items = state["items"]
    tasks = []

    for item in items:
        if item.content_type == ContentType.URL and item.status == ItemStatus.PENDING:
            tasks.append(extract_content(item))
        elif item.content_type == ContentType.IMAGE and item.status == ItemStatus.PENDING:
            tasks.append(analyze_image(item))

    if tasks:
        logger.info("Extracting content from {} items in parallel", len(tasks))
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for r in results:
            if isinstance(r, Exception):
                logger.error("Extraction error: {}", r)
            elif isinstance(r, KnowledgeItem) and r.id:
                await db.update_item(
                    r.id,
                    extracted_text=r.extracted_text,
                    extracted_metadata=r.extracted_metadata,
                    status=r.status,
                )

    state["items"] = items
    return state


async def _step_analyze(state: PipelineState) -> PipelineState:
    """Analyze each item in parallel."""
    from src.processing.nodes.analyze import analyze_item

    items = state["items"]
    tasks = []

    for item in items:
        text = item.extracted_text or item.raw_content
        if len(text.strip()) < 20:
            continue
        tasks.append(analyze_item(text, item.extracted_metadata))

    if tasks:
        logger.info("Analyzing {} items in parallel", len(tasks))
        analyses = await asyncio.gather(*tasks, return_exceptions=True)
        state["analyses"] = [
            a for a in analyses if isinstance(a, dict)
        ]
    else:
        state["analyses"] = []

    return state


async def _step_research(state: PipelineState) -> PipelineState:
    """Research key topics from all analyses."""
    from src.processing.nodes.research import research_topics

    analyses = state.get("analyses", [])
    all_topics: list[str] = []
    summaries: list[str] = []

    for a in analyses:
        all_topics.extend(a.get("topics", []))
        if a.get("summary"):
            summaries.append(a["summary"])

    if all_topics:
        state["research"] = await research_topics(all_topics, summaries)
    else:
        state["research"] = {"research_results": [], "additional_context": ""}

    return state


async def _step_crossref(state: PipelineState) -> PipelineState:
    """Cross-reference items to find connections."""
    from src.processing.nodes.crossref import cross_reference

    analyses = state.get("analyses", [])
    state["cross_refs"] = await cross_reference(analyses)
    return state


async def _step_classify(state: PipelineState) -> PipelineState:
    """Classify and prioritize each item."""
    from src.processing.nodes.classify import classify_item
    from src.processing.nodes.relevance import assess_relevance

    analyses = state.get("analyses", [])
    classified = []

    tasks = [assess_relevance(a) for a in analyses]
    relevances = await asyncio.gather(*tasks, return_exceptions=True)

    for analysis, relevance in zip(analyses, relevances):
        if isinstance(relevance, Exception):
            relevance = {"relevance_score": 5, "actionability": "medium"}
        classified.append(classify_item(analysis, relevance))

    classified.sort(key=lambda x: x.get("priority", 0), reverse=True)
    state["classified"] = classified
    return state


async def _step_consolidate(state: PipelineState) -> PipelineState:
    """Generate the final digest text."""
    from src.processing.nodes.consolidate import consolidate_digest

    classified = state.get("classified", [])
    cross_refs = state.get("cross_refs", {})
    research = state.get("research", {})

    digest = await consolidate_digest(classified, cross_refs, research)
    state["digest_text"] = digest
    return state


async def _step_audio(state: PipelineState) -> PipelineState:
    """Generate audio podcast for theoretical content."""
    digest = state.get("digest_text", "")
    if not digest:
        return state

    theoretical_items = [
        item for item in state.get("classified", [])
        if item.get("output_format") == "theoretical_summary"
    ]

    if not theoretical_items:
        logger.info("No theoretical items — skipping audio generation")
        return state

    try:
        from src.output.audio import generate_audio

        audio_path = await generate_audio(digest)
        state["audio_path"] = audio_path or ""
    except Exception as e:
        logger.warning("Audio generation failed (non-critical): {}", e)
        state["audio_path"] = ""

    return state


async def _deliver(bot: Bot, chat_id: int, state: PipelineState) -> None:
    """Send the digest to the user via Telegram."""
    from src.output.digest import format_for_telegram

    digest_text = state.get("digest_text", "")
    if not digest_text:
        await bot.send_message(chat_id, "No digest content generated.")
        return

    messages = format_for_telegram(digest_text)
    for msg in messages:
        await bot.send_message(chat_id, msg, parse_mode="Markdown")

    audio_path = state.get("audio_path", "")
    if audio_path and Path(audio_path).exists():
        with open(audio_path, "rb") as f:
            await bot.send_audio(
                chat_id,
                audio=f,
                title="KnowledgeArch Digest",
                performer="KnowledgeArch",
            )
