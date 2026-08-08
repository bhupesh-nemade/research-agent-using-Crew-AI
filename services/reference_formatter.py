"""
services/reference_formatter.py

Deterministic, non-LLM construction of:

1. An "evidence index" -- every citable item collected by the
   Research Service, tagged with a short, stable ID (S1, P2, W1, A3).
   Agents cite these IDs instead of reproducing title/domain/url text,
   which is what stops metadata from being lost or invented across
   LLM-to-LLM handoffs.

2. A de-duplicated, numbered reference list (IEEE-style) built
   straight from the ResearchBundle. The LLM never writes references;
   Python builds them here, always.

3. The appendix -- every webpage the Research Service attempted,
   success or failure.

Nothing in this file calls an LLM.
"""

from __future__ import annotations

from typing import Dict, List

from services.schemas import (
    AppendixEntry,
    EvidenceItem,
    ResearchBundle,
    SourceReference,
)


def build_evidence_index(bundle: ResearchBundle) -> Dict[str, EvidenceItem]:
    """
    Assign a short, stable ID to every citable piece of evidence in the
    bundle, in a fixed, deterministic order:

        Google search results -> S1, S2, ...
        Successfully read webpages -> P1, P2, ...
        Wikipedia -> W1
        arXiv papers -> A1, A2, ...

    This function is the single source of truth for ID assignment --
    research_formatter.py (evidence shown to the LLM) and this module's
    own `resolve_source_ids` (evidence resolved back for the report)
    both call it, so IDs can never drift apart.
    """

    index: Dict[str, EvidenceItem] = {}

    for i, result in enumerate(bundle.search_results, start=1):
        source_id = f"S{i}"
        index[source_id] = EvidenceItem(
            source_id=source_id,
            source_type="search_result",
            title=result.title,
            url=result.url,
            domain=result.domain,
            retrieved_at=result.retrieved_at,
        )

    for i, page in enumerate(bundle.pages, start=1):
        if not page.success:
            continue
        source_id = f"P{i}"
        index[source_id] = EvidenceItem(
            source_id=source_id,
            source_type="webpage",
            title=page.title or page.url,
            url=page.url,
            domain=page.domain,
            retrieved_at=page.retrieved_at,
            characters=page.characters,
        )

    if bundle.wikipedia and bundle.wikipedia.found:
        index["W1"] = EvidenceItem(
            source_id="W1",
            source_type="wikipedia",
            title=bundle.wikipedia.title,
            url=bundle.wikipedia.url,
            domain="wikipedia.org",
        )

    for i, paper in enumerate(bundle.arxiv_papers, start=1):
        source_id = f"A{i}"
        index[source_id] = EvidenceItem(
            source_id=source_id,
            source_type="arxiv",
            title=paper.title,
            url=paper.url,
            domain="arxiv.org",
        )

    return index


def resolve_source_ids(
    source_ids: List[str], index: Dict[str, EvidenceItem]
) -> List[SourceReference]:
    """
    Turn a list of LLM-cited IDs (e.g. ["S1", "P4"]) into fully
    resolved SourceReference objects. Unknown / hallucinated IDs are
    silently dropped rather than turned into fake sources -- this is
    the enforcement point that makes "never invent citations" a code
    guarantee instead of a prompt instruction.
    """

    resolved: List[SourceReference] = []
    seen_urls = set()

    for source_id in source_ids:
        item = index.get(source_id.strip())
        if item is None or not item.url:
            continue
        if item.url in seen_urls:
            continue
        seen_urls.add(item.url)

        resolved.append(
            SourceReference(
                source_id=item.source_id,
                title=item.title or item.url,
                url=item.url,
                domain=item.domain,
                source_type=item.source_type,
                retrieved_at=item.retrieved_at or __import__("datetime").datetime.utcnow(),
                characters=item.characters,
            )
        )

    return resolved


def build_reference_list(
    findings_sources: List[List[SourceReference]],
    bundle: ResearchBundle,
) -> List[SourceReference]:
    """
    Build the final, de-duplicated, numbered reference list for the
    report's References section.

    Includes every source actually cited by a finding, plus Wikipedia
    and arXiv papers if they were used (they back the Methodology /
    background context even when not tied to one specific finding).
    De-duplicated by URL. Numbered in first-seen order (ref_number is
    1-indexed, matching the IEEE [1], [2], ... style).
    """

    seen_urls: Dict[str, SourceReference] = {}

    for sources in findings_sources:
        for src in sources:
            if src.url not in seen_urls:
                seen_urls[src.url] = src

    if bundle.wikipedia and bundle.wikipedia.found and bundle.wikipedia.url:
        if bundle.wikipedia.url not in seen_urls:
            seen_urls[bundle.wikipedia.url] = SourceReference(
                source_id="W1",
                title=bundle.wikipedia.title or "Wikipedia",
                url=bundle.wikipedia.url,
                domain="wikipedia.org",
                source_type="wikipedia",
                retrieved_at=__import__("datetime").datetime.utcnow(),
            )

    for i, paper in enumerate(bundle.arxiv_papers, start=1):
        if paper.url and paper.url not in seen_urls:
            seen_urls[paper.url] = SourceReference(
                source_id=f"A{i}",
                title=paper.title,
                url=paper.url,
                domain="arxiv.org",
                source_type="arxiv",
                retrieved_at=__import__("datetime").datetime.utcnow(),
            )

    references = list(seen_urls.values())
    for i, ref in enumerate(references, start=1):
        ref.ref_number = i

    return references


def build_appendix(bundle: ResearchBundle) -> List[AppendixEntry]:
    """
    Every webpage the Research Service attempted, success or failure,
    for the Appendix. This is independent of the evidence index (which
    only includes *successful* pages, since only those are citable).
    """

    entries: List[AppendixEntry] = []

    for page in bundle.pages:
        entries.append(
            AppendixEntry(
                title=page.title or page.url,
                domain=page.domain,
                url=page.url,
                status="Success" if page.success else "Failed",
                characters=page.characters,
                retrieved_at=page.retrieved_at,
            )
        )

    return entries


def format_ieee_reference_text(ref: SourceReference) -> str:
    """Render one reference as an IEEE-style block of text."""

    retrieved = ref.retrieved_at.strftime("%Y-%m-%d") if ref.retrieved_at else "Unknown"

    return (
        f"[{ref.ref_number}]\n"
        f"Title: {ref.title}\n"
        f"Domain: {ref.domain or 'Unknown'}\n"
        f"URL: {ref.url}\n"
        f"Retrieved: {retrieved}"
    )
    
def format_citations(sources: list[SourceReference]) -> str:
    """
    Returns IEEE-style citation text.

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

    return "".join(f"[{n}]" for n in numbers)
