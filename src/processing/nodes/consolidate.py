"""Consolidation node — merges all analyses into a cohesive digest."""

from __future__ import annotations

import json
from typing import Any

import google.genai as genai
from loguru import logger

from src.config import settings

_CONSOLIDATE_PROMPT = """\
You are a knowledge curator creating a comprehensive digest for a tech professional.
You receive analyzed content items with cross-references and research data.

Create a SINGLE cohesive digest that:

1. **Executive Summary** (3-5 sentences): Overview of everything received this period.
2. **Grouped Themes**: Group related items by theme. For each theme:
   - Theme name
   - Combined insights from all items in this theme
   - How the items complement each other
3. **Theoretical Insights**: For conceptual/theoretical content:
   - Key concepts explained clearly
   - Why they matter
   - Connections to other themes
4. **Practical Action Items**: For actionable/practical content:
   - Step-by-step implementation guide
   - Expected benefits
   - Priority and suggested execution order
5. **Connections & Synthesis**: How different items relate to each other and what the combined picture tells us.
6. **Recommendations**: Top 3-5 prioritized recommendations for what to act on first.

Write in the same language as the majority of the content. If mixed, use Hebrew.
Format using Markdown. Be thorough but concise — this should be easy to read and act upon.
"""


async def consolidate_digest(
    classified_items: list[dict[str, Any]],
    cross_refs: dict[str, Any],
    research: dict[str, Any],
) -> str:
    """Generate the final consolidated digest text."""
    items_text = []
    for i, item in enumerate(classified_items):
        items_text.append(
            f"### Item {i + 1} (Priority: {item.get('priority', 5)}/10, "
            f"Type: {item.get('output_format', 'unknown')})\n"
            f"**Summary:** {item.get('summary', '')}\n"
            f"**Topics:** {', '.join(item.get('topics', []))}\n"
            f"**Key Insights:**\n"
            + "\n".join(f"- {ins}" for ins in item.get("key_insights", []))
            + f"\n**Relevance:** {item.get('relevance', {}).get('relevance_explanation', '')}\n"
        )

    cross_ref_text = ""
    if cross_refs.get("connections"):
        cross_ref_text = "\n## Cross-References\n"
        for conn in cross_refs["connections"]:
            items_involved = ", ".join(str(x + 1) for x in conn.get("items", []))
            cross_ref_text += (
                f"- Items {items_involved}: {conn.get('relationship', '')} "
                f"→ {conn.get('insight', '')}\n"
            )
        if cross_refs.get("synthesis"):
            cross_ref_text += f"\n**Synthesis:** {cross_refs['synthesis']}\n"

    research_text = ""
    if research.get("additional_context"):
        research_text = f"\n## Additional Research\n{research['additional_context']}\n"
        if research.get("research_results"):
            research_text += "\n**Sources:**\n"
            for r in research["research_results"][:3]:
                research_text += f"- [{r['title']}]({r['url']}): {r['snippet'][:100]}...\n"

    prompt = (
        "Content items:\n\n"
        + "\n".join(items_text)
        + cross_ref_text
        + research_text
    )

    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        response = client.models.generate_content(
            model=settings.gemini_primary_model,
            contents=prompt,
            config=genai.types.GenerateContentConfig(
                system_instruction=_CONSOLIDATE_PROMPT,
                temperature=0.4,
                max_output_tokens=4000,
            ),
        )

        digest = response.text or ""
        logger.info("Consolidated digest generated ({} chars)", len(digest))
        return digest

    except Exception as e:
        logger.error("Consolidation failed: {}", e)
        fallback_lines = [
            "# Digest\n",
            "Consolidation failed. Here are the individual summaries:\n",
        ]
        for i, item in enumerate(classified_items):
            fallback_lines.append(f"\n## Item {i + 1}\n{item.get('summary', 'N/A')}\n")
        return "\n".join(fallback_lines)
