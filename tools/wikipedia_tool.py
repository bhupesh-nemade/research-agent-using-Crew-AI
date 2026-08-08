"""
tools/wikipedia_tool.py

Fetches a single Wikipedia summary for background context. Uses the
public REST "summary" endpoint directly via `requests` so we avoid an
extra dependency -- this keeps the tool list short and predictable.

Called exactly once by the Research Service.
"""

from __future__ import annotations

import requests

from config import settings
from services.schemas import WikipediaSummary

WIKIPEDIA_SEARCH_ENDPOINT = "https://en.wikipedia.org/w/api.php"
WIKIPEDIA_SUMMARY_ENDPOINT = "https://en.wikipedia.org/api/rest_v1/page/summary/{title}"


def get_wikipedia_summary(topic: str) -> WikipediaSummary:
    """
    Best-effort Wikipedia lookup. Returns found=False rather than
    raising, since Wikipedia is a "nice to have" background source and
    should never break the pipeline.
    """
    try:
        # Step 1: resolve the best-matching page title.
        search_resp = requests.get(
            WIKIPEDIA_SEARCH_ENDPOINT,
            params={
                "action": "query",
                "list": "search",
                "srsearch": topic,
                "format": "json",
                "srlimit": 1,
            },
            timeout=settings.request_timeout_seconds,
        )
        search_resp.raise_for_status()
        results = search_resp.json().get("query", {}).get("search", [])
        if not results:
            return WikipediaSummary(found=False)

        title = results[0]["title"]

        # Step 2: fetch the summary for that title.
        summary_resp = requests.get(
            WIKIPEDIA_SUMMARY_ENDPOINT.format(title=title.replace(" ", "_")),
            timeout=settings.request_timeout_seconds,
        )
        summary_resp.raise_for_status()
        data = summary_resp.json()

        return WikipediaSummary(
            title=data.get("title", title),
            summary=data.get("extract", ""),
            url=data.get("content_urls", {}).get("desktop", {}).get("page", ""),
            found=bool(data.get("extract")),
        )
    except Exception:  # noqa: BLE001 - Wikipedia is optional, never fatal
        return WikipediaSummary(found=False)
