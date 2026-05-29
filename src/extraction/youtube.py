"""YouTube content extraction via yt-dlp (transcript + metadata)."""

from __future__ import annotations

import asyncio
import json
import subprocess
import tempfile
from pathlib import Path

from loguru import logger

from src.storage.models import KnowledgeItem


async def extract_youtube(item: KnowledgeItem) -> KnowledgeItem:
    url = item.raw_content
    logger.info("Extracting YouTube content: {}", url)

    metadata = await _get_metadata(url)
    item.extracted_metadata.update(metadata)

    transcript = await _get_transcript(url)
    if transcript:
        item.extracted_text = transcript
        logger.info("Got transcript ({} chars) for {}", len(transcript), url)
    else:
        item.extracted_text = _build_text_from_metadata(metadata)
        logger.warning("No transcript available for {}, using metadata", url)

    return item


async def _get_metadata(url: str) -> dict:
    """Extract video metadata (title, description, uploader, duration)."""
    try:
        result = await asyncio.to_thread(
            subprocess.run,
            [
                "yt-dlp",
                "--dump-json",
                "--no-download",
                "--no-playlist",
                url,
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            logger.warning("yt-dlp metadata failed: {}", result.stderr[:200])
            return {}

        data = json.loads(result.stdout)
        return {
            "title": data.get("title", ""),
            "uploader": data.get("uploader", ""),
            "description": data.get("description", ""),
            "duration": data.get("duration", 0),
            "view_count": data.get("view_count", 0),
            "upload_date": data.get("upload_date", ""),
            "url": url,
        }
    except Exception as e:
        logger.warning("Failed to get YouTube metadata: {}", e)
        return {"url": url}


async def _get_transcript(url: str) -> str:
    """Extract transcript/subtitles using yt-dlp."""
    with tempfile.TemporaryDirectory() as tmpdir:
        out_template = str(Path(tmpdir) / "subs")
        try:
            result = await asyncio.to_thread(
                subprocess.run,
                [
                    "yt-dlp",
                    "--skip-download",
                    "--write-subs",
                    "--write-auto-subs",
                    "--sub-langs", "en,he,en.*,he.*",
                    "--sub-format", "vtt",
                    "--convert-subs", "srt",
                    "-o", out_template,
                    "--no-playlist",
                    url,
                ],
                capture_output=True,
                text=True,
                timeout=90,
            )

            srt_files = list(Path(tmpdir).glob("*.srt"))
            if not srt_files:
                vtt_files = list(Path(tmpdir).glob("*.vtt"))
                if vtt_files:
                    srt_files = vtt_files

            if not srt_files:
                return ""

            srt_file = srt_files[0]
            raw = srt_file.read_text(encoding="utf-8", errors="replace")
            return _clean_srt(raw)

        except Exception as e:
            logger.warning("Failed to get YouTube transcript: {}", e)
            return ""


def _clean_srt(srt_text: str) -> str:
    """Remove SRT timestamps and numbering, keep only text."""
    lines: list[str] = []
    seen: set[str] = set()
    for line in srt_text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.isdigit():
            continue
        if "-->" in line:
            continue
        if line.startswith("WEBVTT") or line.startswith("Kind:") or line.startswith("Language:"):
            continue
        clean = line.replace("<c>", "").replace("</c>", "")
        clean = clean.strip()
        if clean and clean not in seen:
            seen.add(clean)
            lines.append(clean)
    return " ".join(lines)


def _build_text_from_metadata(metadata: dict) -> str:
    parts = []
    if metadata.get("title"):
        parts.append(f"Title: {metadata['title']}")
    if metadata.get("uploader"):
        parts.append(f"By: {metadata['uploader']}")
    if metadata.get("description"):
        desc = metadata["description"][:2000]
        parts.append(f"Description: {desc}")
    return "\n".join(parts)
