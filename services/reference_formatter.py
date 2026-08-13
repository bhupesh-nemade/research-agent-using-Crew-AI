"""
services/reference_formatter.py

Deterministic, non-LLM construction of:

1. Evidence index
2. Source ID -> real metadata resolution
3. De-duplicated numbered references
4. Appendix of attempted webpages

IMPORTANT:

Source IDs for successful webpages are assigned by
ResearchCrew and stored on ScrapedPage.source_id.

This module MUST NOT generate new webpage Source IDs.

The Python-assigned Source ID is the canonical identity.
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List

from services.schemas import (
    AppendixEntry,
    EvidenceItem,
    ResearchBundle,
    SourceReference,
)


# ============================================================
# EVIDENCE INDEX
# ============================================================

def build_evidence_index(
    bundle: ResearchBundle,
) -> Dict[str, EvidenceItem]:
    """
    Build the canonical evidence index.

    Source ID ownership:

        Search results:
            S1, S2, ...

        Successfully read webpages:
            uses page.source_id assigned by ResearchCrew

        Wikipedia:
            W1

        arXiv:
            A1, A2, ...

    IMPORTANT:

    Webpage IDs are NEVER regenerated here.
    """

    index: Dict[str, EvidenceItem] = {}

    # --------------------------------------------------------
    # Search results
    # --------------------------------------------------------

    for i, result in enumerate(
        bundle.search_results,
        start=1,
    ):

        source_id = f"S{i}"

        index[source_id] = EvidenceItem(
            source_id=source_id,
            source_type="search_result",
            title=result.title,
            url=result.url,
            domain=result.domain,
            retrieved_at=result.retrieved_at,
        )

    # --------------------------------------------------------
    # Successfully read webpages
    #
    # Use page.source_id assigned by ResearchCrew.
    # --------------------------------------------------------

    for page in bundle.pages:

        if not page.success:
            continue

        source_id = page.source_id

        if not source_id:
            # Successful webpage without a Python-assigned
            # Source ID is not safely citable.
            continue

        index[source_id] = EvidenceItem(
            source_id=source_id,
            source_type="webpage",
            title=page.title or page.url,
            url=page.url,
            domain=page.domain,
            retrieved_at=page.retrieved_at,
            characters=page.characters,
        )

    # --------------------------------------------------------
    # Wikipedia
    # --------------------------------------------------------

    if (
        bundle.wikipedia
        and bundle.wikipedia.found
    ):

        index["W1"] = EvidenceItem(
            source_id="W1",
            source_type="wikipedia",
            title=bundle.wikipedia.title,
            url=bundle.wikipedia.url,
            domain="wikipedia.org",
        )

    # --------------------------------------------------------
    # arXiv
    # --------------------------------------------------------

    for i, paper in enumerate(
        bundle.arxiv_papers,
        start=1,
    ):

        source_id = f"A{i}"

        index[source_id] = EvidenceItem(
            source_id=source_id,
            source_type="arxiv",
            title=paper.title,
            url=paper.url,
            domain="arxiv.org",
        )

    return index


# ============================================================
# SOURCE ID RESOLUTION
# ============================================================

def resolve_source_ids(
    source_ids: List[str],
    index: Dict[str, EvidenceItem],
) -> List[SourceReference]:
    """
    Resolve LLM-provided Source IDs against the deterministic
    Python-created evidence index.

    Unknown IDs are rejected.

    URLs/titles/domains are never converted into Source IDs.
    """

    resolved: List[SourceReference] = []

    seen_urls: set[str] = set()

    for source_id in source_ids:

        normalized_id = (
            str(source_id)
            .strip()
            .upper()
        )

        item = index.get(
            normalized_id
        )

        if item is None:
            continue

        if not item.url:
            continue

        if item.url in seen_urls:
            continue

        seen_urls.add(
            item.url
        )

        resolved.append(
            SourceReference(
                source_id=item.source_id,
                title=item.title or item.url,
                url=item.url,
                domain=item.domain,
                source_type=item.source_type,
                retrieved_at=(
                    item.retrieved_at
                    or datetime.utcnow()
                ),
                characters=item.characters,
            )
        )

    return resolved


# ============================================================
# REFERENCE LIST
# ============================================================

def build_reference_list(
    findings_sources: List[List[SourceReference]],
    bundle: ResearchBundle,
) -> List[SourceReference]:
    """
    Build the final reference list ONLY from sources actually
    cited by verified findings.

    Source policy:

    - Sources cited by findings -> References
    - Unused Wikipedia -> excluded
    - Unused arXiv -> excluded
    - Failed webpages -> excluded
    - Duplicate URLs -> de-duplicated

    The Appendix remains responsible for showing every attempted
    webpage, including failed sources.
    """

    seen_urls: Dict[str, SourceReference] = {}

    # --------------------------------------------------------
    # Only sources actually used by verified findings.
    # --------------------------------------------------------

    for sources in findings_sources:

        for source in sources:

            if not source.url:
                continue

            if source.url not in seen_urls:
                seen_urls[source.url] = source

    # --------------------------------------------------------
    # Assign final IEEE reference numbers.
    #
    # Order = first appearance in verified findings.
    # --------------------------------------------------------

    references = list(
        seen_urls.values()
    )

    for number, reference in enumerate(
        references,
        start=1,
    ):
        reference.ref_number = number

    return references
# ============================================================
# APPENDIX
# ============================================================

def build_appendix(
    bundle: ResearchBundle,
) -> List[AppendixEntry]:
    """
    Include every attempted webpage in the appendix.

    Failed pages remain visible here.

    Important:

    Appendix status is independent from citation eligibility.
    """

    entries: List[
        AppendixEntry
    ] = []

    for page in bundle.pages:

        entries.append(
            AppendixEntry(
                title=(
                    page.title
                    or page.url
                ),
                domain=page.domain,
                url=page.url,
                status=(
                    "Success"
                    if page.success
                    else "Failed"
                ),
                characters=page.characters,
                retrieved_at=page.retrieved_at,
                source_id=(
                    page.source_id
                    if page.success
                    else None
                ),
            )
        )

    return entries


# ============================================================
# IEEE REFERENCE FORMAT
# ============================================================

def format_ieee_reference_text(
    ref: SourceReference,
) -> str:
    """
    Render one reference.
    """

    retrieved = (
        ref.retrieved_at.strftime(
            "%Y-%m-%d"
        )
        if ref.retrieved_at
        else "Unknown"
    )

    return (
        f"[{ref.ref_number}]\n"
        f"Title: {ref.title}\n"
        f"Domain: "
        f"{ref.domain or 'Unknown'}\n"
        f"URL: {ref.url}\n"
        f"Retrieved: {retrieved}"
    )


# ============================================================
# CITATIONS
# ============================================================

def format_citations(
    sources: list[
        SourceReference
    ],
) -> str:
    """
    Convert resolved references into IEEE citation text.

    Example:

        [1]

        [1][3]

        [2][4][7]
    """

    if not sources:
        return ""

    numbers = sorted(
        {
            source.ref_number
            for source in sources
            if source.ref_number > 0
        }
    )

    return "".join(
        f"[{number}]"
        for number in numbers
    )