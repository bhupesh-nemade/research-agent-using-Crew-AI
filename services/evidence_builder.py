"""
services/evidence_builder.py

Builds a compact evidence package from the deterministic
ResearchBundle.

This module NEVER calls an LLM.

Its only responsibility is to transform structured research
into structured evidence suitable for the Research Organization Agent.
"""

from __future__ import annotations

from services.schemas import ResearchBundle

LINE = "=" * 100
SECTION = "-" * 100


def build_evidence_package(bundle: ResearchBundle) -> str:
    """
    Convert the ResearchBundle into a compact evidence package.

    No reasoning.

    No summarization.

    No inference.

    Simply preserve the collected evidence in a clean format.
    """

    output = []

    output.append(LINE)
    output.append("RESEARCH EVIDENCE PACKAGE")
    output.append(LINE)
    output.append(f"Research Topic : {bundle.topic}")
    output.append("")

    # =====================================================
    # WEB SOURCES
    # =====================================================

    output.append(LINE)
    output.append("WEB SOURCES")
    output.append(LINE)

    if bundle.pages:

        for index, page in enumerate(bundle.pages, start=1):

            output.append(f"\nSOURCE #{index}")
            output.append(SECTION)

            output.append(f"Title      : {page.title}")
            output.append(f"Domain     : {page.domain}")
            output.append(f"URL        : {page.url}")
            output.append(f"Characters : {page.characters}")

            output.append("\nExtracted Evidence")
            output.append(SECTION)

            output.append(page.content)

            output.append("")

    else:

        output.append("No webpages collected.\n")

    # =====================================================
    # WIKIPEDIA
    # =====================================================

    if bundle.wikipedia and bundle.wikipedia.found:

        output.append(LINE)
        output.append("WIKIPEDIA")
        output.append(LINE)

        output.append(f"Title : {bundle.wikipedia.title}")
        output.append(f"URL   : {bundle.wikipedia.url}")

        output.append("\nSummary\n")
        output.append(bundle.wikipedia.summary)

    # =====================================================
    # ARXIV
    # =====================================================

    if bundle.arxiv_papers:

        output.append(LINE)
        output.append("ACADEMIC SOURCES")
        output.append(LINE)

        for paper in bundle.arxiv_papers:

            output.append(SECTION)

            output.append(f"Title      : {paper.title}")
            output.append(f"Published  : {paper.published}")
            output.append(f"URL        : {paper.url}")

            output.append("\nSummary\n")

            output.append(paper.summary)

            output.append("")

    output.append(LINE)
    output.append("END OF EVIDENCE")
    output.append(LINE)

    return "\n".join(output)