"""
services/research_formatter.py

Converts the deterministic ResearchBundle into a professional,
well-structured evidence package for the Research Organization Agent.

This formatter preserves ALL metadata collected by the Research Service.

The formatter NEVER performs reasoning.

It ONLY formats evidence.
"""

from __future__ import annotations

from datetime import datetime

from services.schemas import ResearchBundle


LINE = "=" * 100
SECTION = "-" * 100


def _format_datetime(dt) -> str:
    if not dt:
        return "Unknown"

    if isinstance(dt, datetime):
        return dt.strftime("%Y-%m-%d %H:%M:%S")

    return str(dt)


def format_research_bundle(bundle: ResearchBundle) -> str:
    """
    Convert ResearchBundle into a structured evidence package.

    The output is designed for LLM consumption while preserving
    complete source metadata.

    Nothing is summarized.

    Nothing is removed.

    Nothing is inferred.
    """

    sections: list[str] = []

    # Source IDs below (S1, P3, W1, A2, ...) are assigned with the same
    # enumeration scheme as services.reference_formatter.build_evidence_index,
    # over this same bundle -- so an ID the agent cites here always
    # resolves to the right source later, deterministically, in Python,
    # with no LLM re-typing of any title/domain/url required.

    # ==========================================================
    # HEADER
    # ==========================================================

    sections.append(LINE)
    sections.append("AI RESEARCH EVIDENCE PACKAGE")
    sections.append(LINE)

    sections.append(f"Research Topic : {bundle.topic}")

    sections.append(
        f"Generated      : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )

    sections.append("")

    # ==========================================================
    # GOOGLE SEARCH RESULTS
    # ==========================================================

    sections.append(LINE)
    sections.append("GOOGLE SEARCH RESULTS")
    sections.append(LINE)

    if bundle.search_results:

        for index, result in enumerate(bundle.search_results, start=1):

            source_id = f"S{index}"

            sections.append(f"\nSEARCH RESULT #{index}  [Source ID: {source_id}]")
            sections.append(SECTION)

            sections.append(f"Source ID          : {source_id}")
            sections.append(f"Rank               : {result.rank}")
            sections.append(f"Title              : {result.title}")
            sections.append(f"Domain             : {result.domain}")
            sections.append(f"URL                : {result.url}")

            if result.snippet:
                sections.append("\nGoogle Snippet")
                sections.append(result.snippet)

            sections.append("")

    else:

        sections.append("No Google search results available.\n")

    # ==========================================================
    # WEBSITE CONTENT
    # ==========================================================

    sections.append(LINE)
    sections.append("WEBSITE EVIDENCE")
    sections.append(LINE)

    successful_pages = [p for p in bundle.pages if p.success]

    if successful_pages:

        for index, page in enumerate(bundle.pages, start=1):

            if not page.success:
                continue

            source_id = f"P{index}"

            sections.append(f"\nSOURCE #{index}  [Source ID: {source_id}]")
            sections.append(SECTION)

            sections.append(f"Source ID          : {source_id}")
            sections.append(f"Status             : SUCCESS")
            sections.append(f"Title              : {page.title}")
            sections.append(f"Domain             : {page.domain}")
            sections.append(f"URL                : {page.url}")

            sections.append(
                f"Retrieved          : {_format_datetime(page.retrieved_at)}"
            )

            sections.append(f"Characters         : {page.characters}")

            if page.content:

                sections.append("\nFULL ARTICLE CONTENT")
                sections.append(SECTION)
                sections.append(page.content)

            sections.append("")

    else:

        sections.append("No webpages were successfully processed.\n")

    failed_pages = [p for p in bundle.pages if not p.success]
    if failed_pages:
        sections.append(f"\n({len(failed_pages)} webpage(s) failed to load and are not citable evidence.)")

    # ==========================================================
    # WIKIPEDIA
    # ==========================================================

    sections.append(LINE)
    sections.append("WIKIPEDIA BACKGROUND")
    sections.append(LINE)

    if bundle.wikipedia and bundle.wikipedia.found:

        sections.append("Source ID : W1")
        sections.append(f"Title : {bundle.wikipedia.title}")
        sections.append(f"URL   : {bundle.wikipedia.url}")

        sections.append("\nSummary")
        sections.append(bundle.wikipedia.summary)

    else:

        sections.append("Wikipedia not used.")

    # ==========================================================
    # ARXIV
    # ==========================================================

    sections.append(LINE)
    sections.append("ARXIV PAPERS")
    sections.append(LINE)

    if bundle.arxiv_papers:

        for index, paper in enumerate(bundle.arxiv_papers, start=1):

            source_id = f"A{index}"

            sections.append(f"\nPAPER #{index}  [Source ID: {source_id}]")
            sections.append(SECTION)

            sections.append(f"Source ID  : {source_id}")
            sections.append(f"Title      : {paper.title}")
            sections.append(f"Published  : {paper.published}")
            sections.append(f"URL        : {paper.url}")

            sections.append("\nSummary")
            sections.append(paper.summary)

    else:

        sections.append("No arXiv papers collected.")

    # ==========================================================
    # AGENT INSTRUCTIONS
    # ==========================================================

    sections.append(LINE)
    sections.append("IMPORTANT INSTRUCTIONS FOR THE RESEARCH ORGANIZATION AGENT")
    sections.append(LINE)

    sections.append(
        """
The evidence above is the ONLY information you may use.

Do NOT perform research.

Do NOT invent facts.

Do NOT invent URLs.

Do NOT invent citations.

Do NOT modify statistics.

EVERY piece of evidence above has a Source ID (e.g. S1, P3, W1, A2).

When you cite a source, cite it ONLY by its Source ID.

Do NOT retype the title, domain, or URL yourself -- just reference the
Source ID. Python will resolve it to the full, correct metadata later.
This is mandatory: a finding with no Source ID is unverifiable and
will be discarded by the next stage.

If multiple sources support a finding,
list all of their Source IDs.

If sources disagree,
preserve both viewpoints.

If evidence is insufficient,
explicitly state that.

Do NOT generate a report.

Do NOT generate conclusions.

Do NOT generate recommendations.

Only organize the evidence.
"""
    )

    sections.append(LINE)
    sections.append("END OF EVIDENCE PACKAGE")
    sections.append(LINE)

    return "\n".join(sections)