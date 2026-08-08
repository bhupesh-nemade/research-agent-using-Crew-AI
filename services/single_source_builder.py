from __future__ import annotations

import re

from services.schemas import ScrapedPage

LINE = "=" * 80


def _extract_statistics(text: str) -> list[str]:
    pattern = r"\b\d+(?:\.\d+)?%?|\$\d+(?:\.\d+)?(?:\s?[MBTmbt])?"
    return list(dict.fromkeys(re.findall(pattern, text)))[:15]


def _extract_years(text: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"\b20\d{2}\b", text)))[:10]


def _extract_companies(text: str) -> list[str]:
    companies = [
        "Google",
        "Microsoft",
        "OpenAI",
        "Meta",
        "Amazon",
        "Apple",
        "IBM",
        "NVIDIA",
        "Anthropic",
        "GitHub",
        "Tesla",
        "Oracle",
    ]

    found = []

    lower = text.lower()

    for company in companies:
        if company.lower() in lower:
            found.append(company)

    return found


def build_single_source_evidence(page: ScrapedPage) -> str:

    content = page.content.strip()

    summary = content[:1500]

    statistics = _extract_statistics(content)

    years = _extract_years(content)

    companies = _extract_companies(content)

    evidence = []

    evidence.append(LINE)
    evidence.append("SOURCE EVIDENCE")
    evidence.append(LINE)

    evidence.append(f"Title      : {page.title}")
    evidence.append(f"Domain     : {page.domain}")
    evidence.append(f"URL        : {page.url}")
    evidence.append(f"Characters : {page.characters}")

    evidence.append("")

    if statistics:
        evidence.append("KEY STATISTICS")
        evidence.append("-" * 40)

        for stat in statistics:
            evidence.append(f"- {stat}")

        evidence.append("")

    if years:
        evidence.append("IMPORTANT YEARS")
        evidence.append("-" * 40)

        for year in years:
            evidence.append(f"- {year}")

        evidence.append("")

    if companies:
        evidence.append("COMPANIES")
        evidence.append("-" * 40)

        for company in companies:
            evidence.append(f"- {company}")

        evidence.append("")

    evidence.append("ARTICLE CONTENT")
    evidence.append("-" * 40)
    evidence.append(summary)

    evidence.append("")

    evidence.append(
        """
Instructions

This evidence comes from ONE source only.

Extract every important finding.

Do NOT compare with other sources.

Do NOT invent facts.

Do NOT invent statistics.

Do NOT invent URLs.

Preserve dates exactly.

Preserve percentages exactly.

Preserve company names exactly.

Return only structured findings.
"""
    )

    return "\n".join(evidence)