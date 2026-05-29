"""Content analysis node — summarizes each item and extracts key insights."""

from __future__ import annotations

from typing import Any

import google.genai as genai
from loguru import logger

from src.config import settings

_ANALYSIS_PROMPT = """\
You are a knowledge analyst. Analyze the following content and provide:

1. **Summary** (2-3 sentences): What is this content about?
2. **Key Insights** (bullet points): The most important takeaways.
3. **Topics** (list): Main topics/themes covered.
4. **Content Type**: Is this primarily "theoretical" (concepts, ideas, research) or "practical" (how-to, tools, actionable steps)?
5. **Relevance Score** (1-10): How relevant and valuable is this content for a tech professional working on AI/software projects?

Respond in the SAME LANGUAGE as the content. If mixed, prefer Hebrew.
Respond ONLY with valid JSON:
{
  "summary": "...",
  "key_insights": ["...", "..."],
  "topics": ["...", "..."],
  "content_type": "theoretical" or "practical",
  "relevance_score": 8
}
"""


async def analyze_item(content: str, metadata: dict[str, Any]) -> dict[str, Any]:
    """Analyze a single content item and return structured analysis."""
    title = metadata.get("title", "")
    source = metadata.get("url", metadata.get("source_platform", ""))

    prompt = f"Content title: {title}\nSource: {source}\n\n{content[:12000]}"

    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        response = client.models.generate_content(
            model=settings.gemini_primary_model,
            contents=prompt,
            config=genai.types.GenerateContentConfig(
                system_instruction=_ANALYSIS_PROMPT,
                temperature=0.3,
                max_output_tokens=1000,
            ),
        )

        import json

        raw = response.text or "{}"
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
            raw = raw.rsplit("```", 1)[0]
        result = json.loads(raw)
        logger.debug("Analysis complete for: {}", title or content[:50])
        return result

    except Exception as e:
        logger.error("Analysis failed: {}", e)
        return {
            "summary": content[:200],
            "key_insights": [],
            "topics": [],
            "content_type": "theoretical",
            "relevance_score": 5,
        }
