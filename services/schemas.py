"""
services/schemas.py

Centralized Pydantic models used throughout the research pipeline.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional, Literal

from pydantic import BaseModel, Field


# ============================================================
# Research Plan
# ============================================================

class ResearchPlanOutput(BaseModel):
    """
    Output produced by the Planner Agent.
    """

    framing: str = ""

    questions: List[str] = Field(
        default_factory=list,
        min_length=4,
        max_length=6,
    )


# ============================================================
# Search Result
# ============================================================

class SearchResult(BaseModel):

    title: str

    url: str

    snippet: str = ""

    domain: str = ""

    rank: int = 0

    research_question: str = ""

    search_query: str = ""

    retrieved_at: datetime = Field(
        default_factory=datetime.utcnow
    )


# ============================================================
# Scraped Page
# ============================================================

class ScrapedPage(BaseModel):

    title: str = ""

    url: str

    domain: str = ""

    content: str = ""

    success: bool = True

    error: Optional[str] = None

    characters: int = 0

    research_question: str = ""

    search_query: str = ""

    retrieved_at: datetime = Field(
        default_factory=datetime.utcnow
    )
        # Python-assigned deterministic source ID.
    source_id: Optional[str] = None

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

    source_id: str = ""

    title: str

    url: str

    domain: str

    source_type: str

    retrieved_at: datetime

    characters: int = 0

    ref_number: int = 0


# ============================================================
# Evidence Item
# ============================================================

class EvidenceItem(BaseModel):

    source_id: str

    source_type: str

    title: str = ""

    url: str = ""

    domain: str = ""

    retrieved_at: Optional[datetime] = None

    characters: int = 0


# ============================================================
# Organized Findings
# ============================================================

class OrganizedFinding(BaseModel):

    research_question: str

    summary: str

    evidence: str

    source_ids: List[str] = Field(
        default_factory=list
    )


class OrganizedFindingsOutput(BaseModel):

    findings: List[OrganizedFinding] = Field(
        default_factory=list
    )


# ============================================================
# Verified Findings
# ============================================================

VerificationStatus = Literal[
    "SUPPORTED",
    "PARTIALLY_SUPPORTED",
    "CONTRADICTED",
    "INSUFFICIENT_EVIDENCE",
]


class VerifiedFinding(BaseModel):
    research_question: str
    finding: str
    evidence: str
    analysis: str
    confidence: str = "High"
    verification_status: VerificationStatus = "SUPPORTED"
    source_ids: List[str] = Field(
        default_factory=list
    )


class VerifiedFindingsOutput(BaseModel):
    findings: List[VerifiedFinding] = Field(
        default_factory=list
    )

# ============================================================
# Writer
# ============================================================

class KeyStatistic(BaseModel):

    label: str

    value: str

    context: str = ""


class WriterNarrative(BaseModel):

    executive_summary: str = ""

    research_objectives: str = ""

    methodology: str = ""

    key_statistics: List[KeyStatistic] = Field(
        default_factory=list
    )

    future_outlook: str = ""

    recommendations: str = ""

    limitations: str = ""

    conclusion: str = ""


# ============================================================
# Final Research Finding
# ============================================================

class ResearchFinding(BaseModel):

    question: str

    finding: str

    evidence: str

    analysis: str

    confidence: str = "High"

    sources: List[SourceReference] = Field(
        default_factory=list
    )


# ============================================================
# Research Bundle
# ============================================================

class ResearchBundle(BaseModel):

    topic: str

    # Planner questions.
    research_questions: List[str] = Field(
        default_factory=list
    )

    # All candidates returned by search.
    search_results: List[SearchResult] = Field(
        default_factory=list
    )

    # Every attempted webpage.
    pages: List[ScrapedPage] = Field(
        default_factory=list
    )

    wikipedia: Optional[WikipediaSummary] = None

    arxiv_papers: List[ArxivPaper] = Field(
        default_factory=list
    )

    findings: List[ResearchFinding] = Field(
        default_factory=list
    )
    source_registry: List[SourceReference] = Field(
        default_factory=list
    )
    # ========================================================
    # Source Collection State
    # ========================================================

    collection_status: str = "PENDING"

    requested_source_count: int = 0

    search_rounds: int = 0

    source_attempts: int = 0

    # Number of questions for which at least one usable
    # source was successfully collected.
    covered_question_count: int = 0

    # Questions that still do not have a usable source.
    uncovered_questions: List[str] = Field(
        default_factory=list
    )

    @property
    def successful_page_count(self) -> int:

        return sum(
            1
            for page in self.pages
            if page.success
        )

    @property
    def failed_page_count(self) -> int:

        return sum(
            1
            for page in self.pages
            if not page.success
        )

    @property
    def all_questions_covered(self) -> bool:

        return (
            len(self.uncovered_questions) == 0
            and len(self.research_questions) > 0
        )


# ============================================================
# Appendix
# ============================================================

class AppendixEntry(BaseModel):

    title: str

    domain: str

    url: str

    status: str

    characters: int = 0

    retrieved_at: Optional[datetime] = None

    # Python-assigned Source ID for successfully
    # readable webpages.
    source_id: Optional[str] = None

# ============================================================
# Final Report
# ============================================================

ResearchReportStatus = Literal[
    "COMPLETED",
    "COMPLETED_WITH_WARNINGS",
    "FAILED",
]


class ReportModel(BaseModel):

    title: str

    topic: str

    generated_at: datetime = Field(
        default_factory=datetime.utcnow
    )

    # --------------------------------------------------------
    # Overall production status
    # --------------------------------------------------------

    status: ResearchReportStatus = "COMPLETED"

    planned_question_count: int = 0

    answered_question_count: int = 0

    unanswered_questions: List[str] = Field(
        default_factory=list
    )

    toc: List[str] = Field(
        default_factory=list
    )

    executive_summary: str = ""

    research_objectives: str = ""

    research_questions: List[str] = Field(
        default_factory=list
    )

    methodology: str = ""

    findings: List[ResearchFinding] = Field(
        default_factory=list
    )

    key_statistics: List[KeyStatistic] = Field(
        default_factory=list
    )

    future_outlook: str = ""

    recommendations: str = ""

    limitations: str = ""

    conclusion: str = ""

    references: List[SourceReference] = Field(
        default_factory=list
    )

    appendix: List[AppendixEntry] = Field(
        default_factory=list
    )