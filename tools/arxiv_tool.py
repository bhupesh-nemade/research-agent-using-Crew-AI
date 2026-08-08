"""
tools/arxiv_tool.py

A single, deterministic arXiv search using arXiv's public Atom API.
Only called once by the Research Service, and only when the topic is
classified as scientific/academic (see services/research_service.py).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import List

import requests

from config import settings
from services.schemas import ArxivPaper

ARXIV_ENDPOINT = "http://export.arxiv.org/api/query"
ATOM_NS = "{http://www.w3.org/2005/Atom}"


def search_arxiv(query: str, max_results: int = 3) -> List[ArxivPaper]:
    """Perform exactly one arXiv search. Returns [] on any failure."""
    try:
        response = requests.get(
            ARXIV_ENDPOINT,
            params={
                "search_query": f"all:{query}",
                "start": 0,
                "max_results": max_results,
                "sortBy": "relevance",
            },
            timeout=settings.request_timeout_seconds,
        )
        response.raise_for_status()

        root = ET.fromstring(response.text)
        papers: List[ArxivPaper] = []

        for entry in root.findall(f"{ATOM_NS}entry"):
            title_el = entry.find(f"{ATOM_NS}title")
            summary_el = entry.find(f"{ATOM_NS}summary")
            id_el = entry.find(f"{ATOM_NS}id")
            published_el = entry.find(f"{ATOM_NS}published")

            if title_el is None or id_el is None:
                continue

            papers.append(
                ArxivPaper(
                    title=title_el.text.strip().replace("\n", " ") if title_el.text else "",
                    summary=(summary_el.text.strip().replace("\n", " ")[:800] if summary_el is not None and summary_el.text else ""),
                    url=id_el.text.strip() if id_el.text else "",
                    published=published_el.text.strip()[:10] if published_el is not None and published_el.text else "",
                )
            )

        return papers

    except Exception:  # noqa: BLE001 - arXiv is optional, never fatal
        return []


SCIENTIFIC_KEYWORDS = {
    "ai", "artificial intelligence", "machine learning", "deep learning",
    "quantum", "physics", "medicine", "biology", "genetics", "neuroscience",
    "chemistry", "astronomy", "mathematics", "algorithm", "computing",
    "robotics", "climate science", "material science", "nanotechnology",
}


def is_scientific_topic(topic: str) -> bool:
    """Lightweight, deterministic keyword check -- no LLM call needed."""
    lowered = topic.lower()
    return any(keyword in lowered for keyword in SCIENTIFIC_KEYWORDS)
