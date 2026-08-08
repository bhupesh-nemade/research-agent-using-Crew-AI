"""
tools/website_reader.py

Reads a webpage and extracts clean article content.

Responsibilities:
- Download page
- Extract readable content
- Remove boilerplate
- Preserve metadata
- Never raise exceptions
"""

from __future__ import annotations

from datetime import datetime
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from config import settings
from services.schemas import ScrapedPage
from services.evidence_extractor import extract_evidence

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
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
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return ""


def _clean_text(text: str) -> str:
    lines = []

    for line in text.splitlines():
        line = " ".join(line.split())
        if len(line) >= 40:
            lines.append(line)

    return "\n\n".join(lines)


def read_url(url: str) -> ScrapedPage:
    """
    Download a webpage and return extracted content.

    Never raises exceptions.
    """

    try:

        response = requests.get(
            url,
            headers=HEADERS,
            timeout=settings.request_timeout_seconds,
        )

        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        for tag in soup(NOISE_TAGS):
            tag.decompose()

        title = (
            soup.title.string.strip()
            if soup.title and soup.title.string
            else url
        )

        article = soup.find("article")

        if article:
            paragraphs = article.find_all("p")
        else:
            paragraphs = soup.find_all("p")

        text = "\n".join(
            p.get_text(" ", strip=True)
            for p in paragraphs
        )

        text = _clean_text(text)

        if not text:
            return ScrapedPage(
                url=url,
                title=title,
                domain=_domain(url),
                success=False,
                error="No readable content found",
                retrieved_at=datetime.utcnow(),
            )

        text = text[: settings.website_read_max_chars]

        text = extract_evidence(text)

        page = ScrapedPage(
            title=title,
            url=url,
            domain=_domain(url),
            content=text,
            success=True,
            characters=len(text),
            retrieved_at=datetime.utcnow(),
        )

        print("=" * 80)
        print("PAGE READ SUCCESS")
        print(f"Title      : {page.title}")
        print(f"Domain     : {page.domain}")
        print(f"Characters : {page.characters}")
        print("=" * 80)

        return page

    except Exception as exc:

        print("=" * 80)
        print("PAGE READ FAILED")
        print(url)
        print(exc)
        print("=" * 80)

        return ScrapedPage(
            url=url,
            domain=_domain(url),
            success=False,
            error=str(exc),
            retrieved_at=datetime.utcnow(),
        )