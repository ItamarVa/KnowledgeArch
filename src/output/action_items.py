"""Step-by-step action items generator for practical content."""

from __future__ import annotations

from typing import Any

import google.genai as genai
from loguru import logger

from src.config import settings

_ACTION_PROMPT = """\
You are a practical implementation advisor. Given practical/actionable content items,
create a clear step-by-step implementation guide.

For each practical item, provide:
1. **What**: What needs to be done
2. **Why**: The benefit and how it helps
3. **Steps**: Numbered, concrete implementation steps
4. **Estimated effort**: Time/complexity estimate
5. **Dependencies**: What needs to happen first

If there are multiple practical items, merge them into a unified action plan
with a logical execution order. Don't repeat overlapping steps.

Write in the same language as the content. Format in Markdown.
"""


async def generate_action_items(practical_items: list[dict[str, Any]]) -> str:
    """Generate a unified action plan from practical content items."""
    if not practical_items:
        return ""

    items_text = []
    for i, item in enumerate(practical_items):
        items_text.append(
            f"### Item {i + 1}\n"
            f"Summary: {item.get('summary', '')}\n"
            f"Insights: {'; '.join(item.get('key_insights', []))}\n"
            f"Topics: {', '.join(item.get('topics', []))}\n"
            f"Relevance: {item.get('relevance', {}).get('relevance_explanation', '')}"
        )

    prompt = "Practical items to create action plan for:\n\n" + "\n\n".join(items_text)

    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        response = client.models.generate_content(
            model=settings.gemini_primary_model,
            contents=prompt,
            config=genai.types.GenerateContentConfig(
                system_instruction=_ACTION_PROMPT,
                temperature=0.3,
                max_output_tokens=2000,
            ),
        )

        result = response.text or ""
        logger.info("Generated action items ({} chars)", len(result))
        return result

    except Exception as e:
        logger.error("Action items generation failed: {}", e)
        fallback = ["## Action Items\n"]
        for i, item in enumerate(practical_items):
            fallback.append(f"{i + 1}. {item.get('summary', 'N/A')}")
        return "\n".join(fallback)
