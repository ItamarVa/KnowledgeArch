"""Web research node — uses Tavily to find additional context on key topics."""

from __future__ import annotations

from loguru import logger

from src.config import settings


async def research_topics(topics: list[str], summaries: list[str]) -> dict:
    """Research key topics using Tavily and return enrichment data."""
    if not settings.tavily_api_key:
        logger.warning("Tavily API key not set — skipping web research")
        return {"research_results": [], "additional_context": ""}

    try:
        from tavily import TavilyClient

        client = TavilyClient(api_key=settings.tavily_api_key)

        unique_topics = list(dict.fromkeys(topics))[:5]

        research_query = " ".join(unique_topics[:3])
        if summaries:
            context = summaries[0][:200]
            research_query = f"{research_query} {context}"

        response = client.search(
            query=research_query,
            search_depth="advanced",
            max_results=5,
            include_answer=True,
        )

        results = []
        for r in response.get("results", []):
            results.append({
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "snippet": r.get("content", "")[:300],
            })

        answer = response.get("answer", "")

        logger.info("Tavily research returned {} results", len(results))
        return {
            "research_results": results,
            "additional_context": answer,
        }

    except Exception as e:
        logger.error("Tavily research failed: {}", e)
        return {"research_results": [], "additional_context": ""}
