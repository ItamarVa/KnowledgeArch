"""Classification node — determines if content is theoretical or practical.

This is already done partially in the analyze node, but this node refines
the classification and tags items for appropriate output formatting.
"""

from __future__ import annotations

from typing import Any


def classify_item(analysis: dict[str, Any], relevance: dict[str, Any]) -> dict[str, Any]:
    """Enrich analysis with refined classification."""
    content_type = analysis.get("content_type", "theoretical")
    actionability = relevance.get("actionability", "medium")

    if content_type == "practical" or actionability == "high":
        output_format = "action_items"
    else:
        output_format = "theoretical_summary"

    return {
        **analysis,
        "relevance": relevance,
        "output_format": output_format,
        "priority": _compute_priority(analysis, relevance),
    }


def _compute_priority(analysis: dict[str, Any], relevance: dict[str, Any]) -> int:
    """Compute a priority score (1-10) for ordering in the digest."""
    base = analysis.get("relevance_score", 5)
    rel = relevance.get("relevance_score", 5)

    score = (base + rel) / 2

    if relevance.get("actionability") == "high":
        score += 1
    if analysis.get("content_type") == "practical":
        score += 0.5

    return min(10, max(1, round(score)))
