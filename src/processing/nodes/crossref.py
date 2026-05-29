"""Cross-referencing node — finds connections between items in a batch."""

from __future__ import annotations

from typing import Any

import google.genai as genai
from loguru import logger

from src.config import settings

_CROSSREF_PROMPT = """\
You are a knowledge analyst. You are given multiple content items from a batch.
Find connections, patterns, and relationships between them.

For each connection found, describe:
1. Which items are connected (by their index numbers)
2. How they relate to each other
3. What unified theme or insight emerges from this connection

Also identify:
- Overarching themes across all items
- Contradictions or different perspectives on the same topic
- A suggested reading/processing order based on dependencies

Respond in Hebrew if most content is in Hebrew, otherwise English.
Respond ONLY with valid JSON:
{
  "connections": [
    {"items": [0, 2], "relationship": "...", "insight": "..."}
  ],
  "overarching_themes": ["...", "..."],
  "contradictions": ["..."],
  "suggested_order": [0, 2, 1, 3],
  "synthesis": "A 2-3 sentence synthesis of how all items relate."
}
"""


async def cross_reference(analyses: list[dict[str, Any]]) -> dict[str, Any]:
    """Find connections between analyzed items."""
    if len(analyses) < 2:
        return {
            "connections": [],
            "overarching_themes": analyses[0].get("topics", []) if analyses else [],
            "contradictions": [],
            "suggested_order": list(range(len(analyses))),
            "synthesis": analyses[0].get("summary", "") if analyses else "",
        }

    items_text = []
    for i, a in enumerate(analyses):
        items_text.append(
            f"[Item {i}] {a.get('summary', '')}\n"
            f"Topics: {', '.join(a.get('topics', []))}\n"
            f"Key insights: {'; '.join(a.get('key_insights', []))}"
        )

    prompt = "Items to cross-reference:\n\n" + "\n\n".join(items_text)

    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        response = client.models.generate_content(
            model=settings.gemini_primary_model,
            contents=prompt,
            config=genai.types.GenerateContentConfig(
                system_instruction=_CROSSREF_PROMPT,
                temperature=0.3,
                max_output_tokens=1500,
            ),
        )

        import json

        raw = response.text or "{}"
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
            raw = raw.rsplit("```", 1)[0]
        result = json.loads(raw)
        logger.info("Cross-referencing found {} connections", len(result.get("connections", [])))
        return result

    except Exception as e:
        logger.error("Cross-referencing failed: {}", e)
        return {
            "connections": [],
            "overarching_themes": [],
            "contradictions": [],
            "suggested_order": list(range(len(analyses))),
            "synthesis": "",
        }
