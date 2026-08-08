"""
services/schemas.py

Centralized data models used across the AI Research Agent.

These schemas preserve metadata throughout the research pipeline,
allowing the Writer Agent to generate professional reports with
proper citations, references, and appendices.

Nothing in the pipeline should convert structured data into raw text.
Each stage should pass these models forward.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


# ============================================================
# Google Search Result
# ============================================================

class SearchResult(BaseModel):
    """
    Represents a single search result returned by Serper.
    """

    title: str
    url: str
    snippet: str = ""

    domain: str = ""

    rank: int = 0

    retrieved_at: datetime = Field(default_factory=datetime.utcnow)


# ============================================================
# Website Reader Output
# ============================================================

class ScrapedPage(BaseModel):
    """
    Represents readable content extracted from a webpage.
    """

    title: str = ""

    url: str

    domain: str = ""

    content: str = ""

    success: bool = True

    error: Optional[str] = None

    characters: int = 0

    retrieved_at: datetime = Field(default_factory=datetime.utcnow)


# ============================================================
# Wikipedia
# ============================================================

class WikipediaSummary(BaseModel):

    title: str = ""

    summary: str = ""

    url: str = ""

    found: bool = False


# ============================================================
# arXiv
# ============================================================

class ArxivPaper(BaseModel):

    title: str

    summary: str

    url: str

    published: str = ""


# ============================================================
# Source Reference
# ============================================================

class SourceReference(BaseModel):
    """
    Source metadata used inside the final report.
    """

    source_id: str = ""

    title: str

    url: str

    domain: str

    source_type: str

    retrieved_at: datetime

    characters: int = 0

    # Assigned deterministically by reference_formatter.py once the
    # final, de-duplicated reference list is built. Never set by an LLM.
    ref_number: int = 0


# ============================================================
# Evidence Index Entry
# ============================================================

class EvidenceItem(BaseModel):
    """
    One citable unit of evidence, tagged with a short, stable ID
    (e.g. "S3", "P1", "W1", "A2") that agents cite instead of
    reproducing title/domain/url text. Python resolves the ID back
    to full metadata -- this is what stops metadata from drifting or
    disappearing across LLM-to-LLM handoffs.
    """

    source_id: str

    source_type: str  # "search_result" | "webpage" | "wikipedia" | "arxiv"

    title: str = ""

    url: str = ""

    domain: str = ""

    retrieved_at: Optional[datetime] = None

    characters: int = 0


# ============================================================
# Structured LLM stage outputs (CrewAI output_pydantic)
# ============================================================

class OrganizedFinding(BaseModel):
    """One finding produced by the Researcher (organization) stage."""

    research_question: str

    summary: str

    evidence: str

    # Short evidence IDs only (e.g. ["S1", "P4"]) -- never full metadata.
    source_ids: List[str] = Field(default_factory=list)


class OrganizedFindingsOutput(BaseModel):
    """Structured output_pydantic contract for the Researcher task."""

    findings: List[OrganizedFinding] = Field(default_factory=list)


class VerifiedFinding(BaseModel):
    """One finding produced by the Verifier stage."""

    research_question: str

    finding: str

    evidence: str

    analysis: str

    confidence: str = "High"  # High | Medium | Low

    source_ids: List[str] = Field(default_factory=list)


class VerifiedFindingsOutput(BaseModel):
    """Structured output_pydantic contract for the Verifier task."""

    findings: List[VerifiedFinding] = Field(default_factory=list)


class KeyStatistic(BaseModel):
    label: str
    value: str
    context: str = ""


class WriterNarrative(BaseModel):
    """
    Structured output_pydantic contract for the Writer task.

    The Writer ONLY produces narrative prose. It never produces
    References or Appendix -- those are built deterministically by
    Python (reference_formatter.py / report_builder.py) directly from
    the ResearchBundle, so they can never be invented or dropped.
    """

    executive_summary: str = ""
    research_objectives: str = ""
    methodology: str = ""
    key_statistics: List[KeyStatistic] = Field(default_factory=list)
    future_outlook: str = ""
    recommendations: str = ""
    limitations: str = ""
    conclusion: str = ""


# ============================================================
# Verified Finding (final, resolved form used by the report)
# ============================================================

class ResearchFinding(BaseModel):
    """
    A verified research finding with fully resolved source metadata.

    `sources` is populated by Python (resolving `source_ids` against
    the evidence index) -- never written directly by an LLM.
    """

    question: str

    finding: str

    evidence: str

    analysis: str

    confidence: str = "High"

    sources: List[SourceReference] = Field(default_factory=list)


# ============================================================
# Research Bundle
# ============================================================

class ResearchBundle(BaseModel):
    """
    Everything collected by the deterministic Research Service.

    This object is passed through the pipeline.

    Research Service
            ↓
    Verifier Agent
            ↓
    Writer Agent
            ↓
    PDF Generator
    """

    topic: str

    # Raw Search Results
    search_results: List[SearchResult] = Field(default_factory=list)

    # Readable webpages
    pages: List[ScrapedPage] = Field(default_factory=list)

    # Wikipedia
    wikipedia: Optional[WikipediaSummary] = None

    # Academic Papers
    arxiv_papers: List[ArxivPaper] = Field(default_factory=list)

    # Verified Findings
    findings: List[ResearchFinding] = Field(default_factory=list)


# ============================================================
# Appendix Entry
# ============================================================

class AppendixEntry(BaseModel):
    """One row of the 'every processed webpage' appendix table."""

    title: str
    domain: str
    url: str
    status: str  # "Success" | "Failed"
    characters: int = 0
    retrieved_at: Optional[datetime] = None


# ============================================================
# Final Structured Report Model
# ============================================================

class ReportModel(BaseModel):
    """
    The single, render-agnostic representation of the final report.

    Built once by report_builder.py from (topic, WriterNarrative,
    List[ResearchFinding], ResearchBundle). Both the HTML renderer and
    the PDF/DOCX renderers render off this same object, so there is
    only one source of truth for what the report contains.
    """

    title: str
    topic: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    toc: List[str] = Field(default_factory=list)

    executive_summary: str = ""
    research_objectives: str = ""
    research_questions: List[str] = Field(default_factory=list)
    methodology: str = ""

    findings: List[ResearchFinding] = Field(default_factory=list)

    key_statistics: List[KeyStatistic] = Field(default_factory=list)

    future_outlook: str = ""
    recommendations: str = ""
    limitations: str = ""
    conclusion: str = ""

    # Built deterministically by reference_formatter.py
    references: List[SourceReference] = Field(default_factory=list)

    # Every webpage the Research Service attempted, success or failure
    appendix: List[AppendixEntry] = Field(default_factory=list)