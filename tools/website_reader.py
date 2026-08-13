"""
tools/website_reader.py

Reads a webpage and extracts clean article content.

The tool never calls an LLM.
"""

from __future__ import annotations

import time
from datetime import datetime
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from config import settings
from services.evidence_extractor import extract_evidence
from services.schemas import ScrapedPage
from services.url_guard import UnsafeURLError, safe_get


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 "
        "(Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 "
        "(KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    )
}


NOISE_TAGS = [
    "script",
    "style",
    "nav",
    "footer",
    "header",
    "aside",
    "form",
    "noscript",
    "svg",
]


def _domain(url: str) -> str:

    try:
        return urlparse(
            url
        ).netloc.replace(
            "www.",
            "",
        )

    except Exception:
        return ""


def _clean_text(text: str) -> str:

    lines = []

    for line in text.splitlines():

        line = " ".join(
            line.split()
        )

        if len(line) >= 40:
            lines.append(line)

    return "\n\n".join(lines)


def read_url(
    url: str,
    research_question: str = "",
    search_query: str = "",
) -> ScrapedPage:
    """
    Read a webpage.

    Temporary failures are retried according to configuration.
    """

    attempts = (
        1 +
        settings.website_max_retries
    )

    last_error = None

    for attempt in range(
        1,
        attempts + 1,
    ):

        try:

            response = safe_get(
                url,
                headers=HEADERS,
                timeout=settings.request_timeout_seconds,
            )

            response.raise_for_status()

            content_type = (
                response.headers.get(
                    "Content-Type",
                    "",
                ).lower()
            )

            if (
                content_type
                and "html" not in content_type
            ):
                return ScrapedPage(
                    url=url,
                    domain=_domain(url),
                    success=False,
                    error=(
                        "Unsupported content type: "
                        f"{content_type}"
                    ),
                    research_question=research_question,
                    search_query=search_query,
                    retrieved_at=datetime.utcnow(),
                )

            soup = BeautifulSoup(
                response.text,
                "html.parser",
            )

            for tag in soup(
                NOISE_TAGS
            ):
                tag.decompose()

            title = (
                soup.title.string.strip()
                if soup.title
                and soup.title.string
                else url
            )

            article = soup.find(
                "article"
            )

            if article:
                paragraphs = (
                    article.find_all("p")
                )
            else:
                paragraphs = (
                    soup.find_all("p")
                )

            text = "\n".join(
                p.get_text(
                    " ",
                    strip=True,
                )
                for p in paragraphs
            )

            text = _clean_text(
                text
            )

            if not text:

                return ScrapedPage(
                    url=url,
                    title=title,
                    domain=_domain(url),
                    success=False,
                    error=(
                        "No readable content found"
                    ),
                    research_question=research_question,
                    search_query=search_query,
                    retrieved_at=datetime.utcnow(),
                )

            text = text[
                :settings.website_read_max_chars
            ]

            text = extract_evidence(
                text
            )

            return ScrapedPage(
                title=title,
                url=url,
                domain=_domain(url),
                content=text,
                success=True,
                characters=len(text),
                research_question=research_question,
                search_query=search_query,
                retrieved_at=datetime.utcnow(),
            )

        except requests.RequestException as exc:

            last_error = exc

            if attempt < attempts:
                time.sleep(
                    1.0 * attempt
                )

        except Exception as exc:

            return ScrapedPage(
                url=url,
                domain=_domain(url),
                success=False,
                error=str(exc),
                research_question=research_question,
                search_query=search_query,
                retrieved_at=datetime.utcnow(),
            )

    return ScrapedPage(
        url=url,
        domain=_domain(url),
        success=False,
        error=str(last_error),
        research_question=research_question,
        search_query=search_query,
        retrieved_at=datetime.utcnow(),
    )