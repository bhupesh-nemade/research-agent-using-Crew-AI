"""
tools/serper_tool.py

Deterministic wrapper around the Serper Google Search API.

The Research Service calls this exactly once.

Responsibilities:

- Execute one Google search.
- Retry on transient failures.
- Remove duplicate URLs.
- Populate metadata.
- Never call an LLM.
"""

from __future__ import annotations

import time
from datetime import datetime
from urllib.parse import urlparse
from typing import List

import requests

from config import settings
from services.schemas import SearchResult

SERPER_ENDPOINT = "https://google.serper.dev/search"


class SerperError(Exception):
    """Raised when the Serper API fails after all retries."""


def _extract_domain(url: str) -> str:
    """Extract domain name from URL."""
    try:
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return ""


def search_google(
    query: str,
    num_results: int = 5,
) -> List[SearchResult]:
    """
    Execute exactly one Google search using Serper.

    Returns:
        List[SearchResult]
    """

    if not settings.serper_api_key:
        raise SerperError("SERPER_API_KEY is missing.")

    headers = {
        "X-API-KEY": settings.serper_api_key,
        "Content-Type": "application/json",
    }

    payload = {
        "q": query,
        "num": num_results,
    }

    attempts = 1 + settings.serper_max_retries
    last_error = None

    for attempt in range(1, attempts + 1):

        try:

            response = requests.post(
                SERPER_ENDPOINT,
                headers=headers,
                json=payload,
                timeout=settings.request_timeout_seconds,
            )

            response.raise_for_status()

            data = response.json()

            organic = data.get("organic", [])

            results: List[SearchResult] = []

            seen_urls = set()

            for rank, item in enumerate(organic, start=1):

                url = item.get("link", "").strip()

                if not url:
                    continue

                if url in seen_urls:
                    continue

                seen_urls.add(url)

                result = SearchResult(
                    title=item.get("title", "").strip(),
                    url=url,
                    snippet=item.get("snippet", "").strip(),
                    domain=_extract_domain(url),
                    rank=rank,
                    retrieved_at=datetime.utcnow(),
                )

                results.append(result)

                print("=" * 80)
                print(f"[{rank}] {result.title}")
                print(result.url)
                print("=" * 80)

                if len(results) >= num_results:
                    break

            return results

        except Exception as exc:

            last_error = exc

            if attempt < attempts:
                time.sleep(1.5 * attempt)

    raise SerperError(
        f"Serper search failed after {attempts} attempts.\n{last_error}"
    )