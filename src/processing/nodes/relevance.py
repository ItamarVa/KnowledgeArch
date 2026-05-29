"""Relevance assessment node — checks items against project context."""

from __future__ import annotations

from typing import Any

import google.genai as genai
from loguru import logger

from src.config import settings
from src.storage.database import db

_RELEVANCE_PROMPT = """\
You are a relevance assessor. Given a content analysis and optional project context,
assess how relevant this content is to the user's work and projects.

If project context is provided, score relevance specifically to those projects.
If no context is provided, score general relevance to a tech professional working on AI/software.

Respond ONLY with valid JSON:
{
  "relevance_score": 8,
  "relevance_explanation": "Why this is relevant...",
  "applicable_projects": ["project name if applicable"],
  "actionability": "high/medium/low"
}
"""


async def assess_relevance(analysis: dict[str, Any]) -> dict[str, Any]:
    """Assess relevance of an analyzed item against project context."""
    project_context = await db.get_project_context()

    summary = analysis.get("summary", "")
    topics = ", ".join(analysis.get("topics", []))
    insights = "; ".join(analysis.get("key_insights", []))

    prompt = (
        f"Content summary: {summary}\n"
        f"Topics: {topics}\n"
        f"Key insights: {insights}\n"
    )

    if project_context:
        prompt += f"\nProject context:\n{project_context}"
    else:
        prompt += "\nNo specific project context provided. Assess general tech relevance."

    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        response = client.models.generate_content(
            model=settings.gemini_lite_model,
            contents=prompt,
            config=genai.types.GenerateContentConfig(
                system_instruction=_RELEVANCE_PROMPT,
                temperature=0.2,
                max_output_tokens=300,
            ),
        )

        import json

        raw = response.text or "{}"
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
            raw = raw.rsplit("```", 1)[0]
        return json.loads(raw)

    except Exception as e:
        logger.error("Relevance assessment failed: {}", e)
        return {
            "relevance_score": analysis.get("relevance_score", 5),
            "relevance_explanation": "",
            "applicable_projects": [],
            "actionability": "medium",
        }
