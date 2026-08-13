"""
services/report_builder.py

Builds the final ReportModel from:

- Planner output stored in ResearchBundle
- Writer narrative
- Verifier findings
- Deterministic source metadata

Production rule:

Python is authoritative for:

- planned question count
- answered question count
- unanswered questions
- report status
- source/reference mapping
- appendix construction

The Writer is responsible only for narrative prose.

No LLM calls happen in this module.
"""

from __future__ import annotations

from typing import List

from services.reference_formatter import (
    build_appendix,
    build_evidence_index,
    build_reference_list,
    format_citations,
    format_ieee_reference_text,
    resolve_source_ids,
)

from services.schemas import (
    ReportModel,
    ResearchBundle,
    ResearchFinding,
    VerifiedFinding,
    WriterNarrative,
)


SECTION_ORDER = [
    "Executive Summary",
    "Research Objectives",
    "Research Questions",
    "Methodology",
    "Main Findings",
    "Key Statistics",
    "Future Outlook",
    "Recommendations",
    "Limitations",
    "Conclusion",
    "References",
    "Appendix",
]


# ============================================================
# QUESTION HELPERS
# ============================================================


def _normalize_question(
    question: str,
) -> str:

    return " ".join(
        (question or "").split()
    ).strip().lower()


def _build_question_coverage(
    bundle: ResearchBundle,
    verified_findings: List[VerifiedFinding],
) -> tuple[
    List[str],
    List[str],
]:
    """
    Determine planned and unanswered questions.

    Planner output is authoritative.

    A question is considered answered only when a verified
    finding exists for that question.
    """

    planned_questions = [
        question.strip()
        for question in bundle.research_questions
        if question
        and question.strip()
    ]

    answered_question_keys = {
        _normalize_question(
            finding.research_question
        )
        for finding in verified_findings
        if finding.research_question
    }

    unanswered_questions = [
        question
        for question in planned_questions
        if (
            _normalize_question(question)
            not in answered_question_keys
        )
    ]

    return (
        planned_questions,
        unanswered_questions,
    )


# ============================================================
# NARRATIVE HELPERS
# ============================================================


def _build_research_objectives(
    narrative_objectives: str,
    planned_questions: List[str],
    unanswered_questions: List[str],
) -> str:
    """
    Build deterministic research objectives text.

    The Writer's narrative is preserved, but Python adds the
    authoritative coverage statement.
    """

    planned_count = len(
        planned_questions
    )

    answered_count = (
        planned_count
        - len(unanswered_questions)
    )

    base_text = (
        narrative_objectives.strip()
        if narrative_objectives
        else
        (
            "This research evaluated the planned research "
            "questions using collected and verified evidence."
        )
    )

    coverage_statement = (
        f"This research planned {planned_count} "
        f"research question"
        f"{'' if planned_count == 1 else 's'} "
        f"and produced verified findings for "
        f"{answered_count} "
        f"question"
        f"{'' if answered_count == 1 else 's'}."
    )

    if unanswered_questions:

        unanswered_text = (
            " The remaining "
            f"{len(unanswered_questions)} "
            "question"
            f"{'' if len(unanswered_questions) == 1 else 's'} "
            "did not have sufficient verified evidence "
            "for inclusion."
        )

    else:

        unanswered_text = (
            " All planned questions received verified findings."
        )

    return (
        f"{base_text}\n\n"
        f"{coverage_statement}"
        f"{unanswered_text}"
    )


def _build_limitations(
    narrative_limitations: str,
    unanswered_questions: List[str],
    planned_questions: List[str],
) -> str:
    """
    Add deterministic coverage limitations to the Writer's
    narrative limitations.
    """

    base_text = (
        narrative_limitations.strip()
        if narrative_limitations
        else
        (
            "The report is limited by the quality and coverage "
            "of the sources that could be successfully retrieved "
            "and read."
        )
    )

    planned_count = len(
        planned_questions
    )

    if unanswered_questions:

        unanswered_lines = "\n".join(
            f"- {question}"
            for question in unanswered_questions
        )

        coverage_note = (
            "\n\n"
            f"{len(unanswered_questions)} of "
            f"{planned_count} planned research questions "
            "did not receive verified findings:\n"
            f"{unanswered_lines}"
        )

        return (
            f"{base_text}"
            f"{coverage_note}"
        )

    return (
        f"{base_text}\n\n"
        "All planned research questions received verified findings."
    )


def _build_executive_summary(
    narrative_summary: str,
    planned_questions: List[str],
    unanswered_questions: List[str],
) -> str:
    """
    Add deterministic research coverage to the executive summary.
    """

    base_text = (
        narrative_summary.strip()
        if narrative_summary
        else
        "Insufficient verified evidence found."
    )

    planned_count = len(
        planned_questions
    )

    answered_count = (
        planned_count
        - len(unanswered_questions)
    )

    coverage_statement = (
        f"Coverage: {answered_count} of "
        f"{planned_count} planned research questions "
        "produced verified findings."
    )

    return (
        f"{base_text}\n\n"
        f"{coverage_statement}"
    )


# ============================================================
# BUILD REPORT
# ============================================================


def build_report_model(
    topic: str,
    verified_findings: List[VerifiedFinding],
    narrative: WriterNarrative,
    bundle: ResearchBundle,
) -> ReportModel:
    """
    Combine Writer narrative + verified findings + deterministic
    evidence metadata into ReportModel.

    Python remains authoritative for:

    - research questions
    - answered/unanswered questions
    - report status
    - reference mapping
    - appendix construction
    """

    evidence_index = (
        build_evidence_index(
            bundle
        )
    )

    resolved_findings: List[
        ResearchFinding
    ] = []

    # ========================================================
    # RESOLVE VERIFIED FINDINGS
    # ========================================================

    for vf in verified_findings:

        sources = resolve_source_ids(
            vf.source_ids,
            evidence_index,
        )

        confidence = (
            vf.confidence
            if sources
            else "Low"
        )

        finding_text = (
            vf.finding
        )

        if (
            not sources
            and
            "insufficient"
            not in finding_text.lower()
        ):

            finding_text += (
                " (Insufficient verified evidence found.)"
            )

        resolved_findings.append(
            ResearchFinding(
                question=vf.research_question,
                finding=finding_text,
                evidence=vf.evidence,
                analysis=vf.analysis,
                confidence=confidence,
                sources=sources,
            )
        )

    # ========================================================
    # REFERENCE LIST
    # ========================================================

    references = (
        build_reference_list(
            [
                finding.sources
                for finding in resolved_findings
            ],
            bundle,
        )
    )

    # ========================================================
    # STAMP FINAL IEEE REFERENCE NUMBERS
    # ========================================================

    ref_number_by_url = {
        reference.url:
        reference.ref_number
        for reference in references
    }

    for finding in resolved_findings:

        for source in finding.sources:

            source.ref_number = (
                ref_number_by_url.get(
                    source.url,
                    0,
                )
            )

    # ========================================================
    # APPENDIX
    #
    # IMPORTANT:
    # This belongs here as structured ReportModel data.
    # Markdown "lines.append()" belongs only in render_markdown().
    # ========================================================

    appendix = build_appendix(
        bundle
    )

    # ========================================================
    # QUESTION COVERAGE
    # ========================================================

    (
        research_questions,
        unanswered_questions,
    ) = _build_question_coverage(
        bundle=bundle,
        verified_findings=verified_findings,
    )

    # ========================================================
    # DETERMINISTIC NARRATIVE FIELDS
    # ========================================================

    executive_summary = (
        _build_executive_summary(
            narrative_summary=(
                narrative.executive_summary
            ),
            planned_questions=(
                research_questions
            ),
            unanswered_questions=(
                unanswered_questions
            ),
        )
    )

    research_objectives = (
        _build_research_objectives(
            narrative_objectives=(
                narrative.research_objectives
            ),
            planned_questions=(
                research_questions
            ),
            unanswered_questions=(
                unanswered_questions
            ),
        )
    )

    limitations = (
        _build_limitations(
            narrative_limitations=(
                narrative.limitations
            ),
            unanswered_questions=(
                unanswered_questions
            ),
            planned_questions=(
                research_questions
            ),
        )
    )

    # ========================================================
    # REPORT STATUS
    # ========================================================

    planned_question_count = len(
        research_questions
    )

    answered_question_count = (
        planned_question_count
        - len(unanswered_questions)
    )

    if answered_question_count == 0:

        report_status = "FAILED"

    elif unanswered_questions:

        report_status = (
            "COMPLETED_WITH_WARNINGS"
        )

    else:

        report_status = "COMPLETED"

    # ========================================================
    # FINAL REPORT MODEL
    # ========================================================

    return ReportModel(
        title=(
            f"AI Research Report: {topic}"
        ),

        topic=topic,

        toc=SECTION_ORDER,

        # ----------------------------------------------------
        # Deterministic report status
        # ----------------------------------------------------

        status=report_status,

        planned_question_count=(
            planned_question_count
        ),

        answered_question_count=(
            answered_question_count
        ),

        unanswered_questions=(
            unanswered_questions
        ),

        # ----------------------------------------------------
        # Narrative
        # ----------------------------------------------------

        executive_summary=(
            executive_summary
        ),

        research_objectives=(
            research_objectives
        ),

        research_questions=(
            research_questions
        ),

        methodology=(
            narrative.methodology
        ),

        findings=(
            resolved_findings
        ),

        key_statistics=(
            narrative.key_statistics
        ),

        future_outlook=(
            narrative.future_outlook
        ),

        recommendations=(
            narrative.recommendations
        ),

        limitations=(
            limitations
        ),

        conclusion=(
            narrative.conclusion
        ),

        # ----------------------------------------------------
        # Deterministic evidence
        # ----------------------------------------------------

        references=(
            references
        ),

        appendix=(
            appendix
        ),
    )


# ============================================================
# CITATIONS
# ============================================================


def cite(
    sources,
) -> str:
    """
    Convert SourceReference objects into IEEE-style citations.
    """

    return format_citations(
        sources
    )


# ============================================================
# MARKDOWN RENDERER
# ============================================================


def render_markdown(
    report: ReportModel,
) -> str:
    """
    Convert ReportModel into Markdown.

    This Markdown is used by:

    - Streamlit viewer
    - PDF generator
    - DOCX generator

    `lines` exists only inside this function.
    """

    lines: List[str] = []

    # ========================================================
    # COVER
    # ========================================================

    lines.append(
        f"# {report.title}"
    )

    lines.append("")

    lines.append(
        f"Research Topic: {report.topic}"
    )

    lines.append(
        "Generated Date: "
        f"{report.generated_at.strftime('%Y-%m-%d')}"
    )

    lines.append(
        "Prepared By: AI Research Agent"
    )

    lines.append("")

    # ========================================================
    # REPORT STATUS
    # ========================================================

    lines.append(
        "### Research Status"
    )

    lines.append(
        f"**Status:** {report.status}"
    )

    lines.append(
        f"**Planned Questions:** "
        f"{report.planned_question_count}"
    )

    lines.append(
        f"**Answered Questions:** "
        f"{report.answered_question_count}"
    )

    if report.unanswered_questions:

        lines.append(
            "**Unanswered Questions:**"
        )

        for question in (
            report.unanswered_questions
        ):

            lines.append(
                f"- {question}"
            )

    else:

        lines.append(
            "**Unanswered Questions:** None"
        )

    lines.append("")

    # ========================================================
    # TABLE OF CONTENTS
    # ========================================================

    lines.append(
        "## Table of Contents"
    )

    for index, section in enumerate(
        report.toc,
        start=1,
    ):

        lines.append(
            f"- {index}. {section}"
        )

    lines.append("")

    # ========================================================
    # EXECUTIVE SUMMARY
    # ========================================================

    lines.append(
        "## Executive Summary"
    )

    summary = (
        report.executive_summary
        or
        "Insufficient verified evidence found."
    )

    lines.append(
        summary
    )

    lines.append("")

    # ========================================================
    # RESEARCH OBJECTIVES
    # ========================================================

    lines.append(
        "## Research Objectives"
    )

    objectives = (
        report.research_objectives
        or
        "Insufficient verified evidence found."
    )

    lines.append(
        objectives
    )

    lines.append("")

    # ========================================================
    # RESEARCH QUESTIONS
    # ========================================================

    lines.append(
        "## Research Questions"
    )

    if report.research_questions:

        for question in (
            report.research_questions
        ):

            lines.append(
                f"- {question}"
            )

    else:

        lines.append(
            "No research questions were planned."
        )

    lines.append("")

    # ========================================================
    # METHODOLOGY
    # ========================================================

    lines.append(
        "## Methodology"
    )

    methodology = (
        report.methodology
        or
        (
            "Evidence was collected using Google Search "
            "(Serper), webpage extraction, Wikipedia, "
            "and arXiv where applicable. The evidence "
            "was organized, verified, and assembled "
            "into this report."
        )
    )

    lines.append(
        methodology
    )

    lines.append("")

    # ========================================================
    # MAIN FINDINGS
    # ========================================================

    lines.append(
        "## Main Findings"
    )

    if report.findings:

        for index, finding in enumerate(
            report.findings,
            start=1,
        ):

            lines.append(
                f"### Finding {index}: "
                f"{finding.question}"
            )

            lines.append("")

            # ------------------------------------------------
            # Finding
            # ------------------------------------------------

            lines.append(
                "**Finding**"
            )

            finding_citation = cite(
                finding.sources
            )

            finding_text = (
                finding.finding
            )

            if finding_citation:
                finding_text += (
                    f" {finding_citation}"
                )

            lines.append(
                finding_text
            )
            # ------------------------------------------------
            # Evidence
            # ------------------------------------------------

            lines.append(
                "**Evidence**"
            )

            lines.append(
                finding.evidence
            )

            lines.append("")

            # ------------------------------------------------
            # Analysis
            # ------------------------------------------------

            lines.append(
                "**Analysis**"
            )

            lines.append(
                finding.analysis
            )
            lines.append("")

            # ------------------------------------------------
            # Confidence
            # ------------------------------------------------

            lines.append(
                f"**Confidence:** "
                f"{finding.confidence}"
            )

            lines.append("")

            # ------------------------------------------------
            # Sources
            # ------------------------------------------------

            if finding.sources:

                lines.append(
                    "**Sources Used**"
                )

                for source in finding.sources:

                    lines.append(
                        f"- [{source.ref_number}] "
                        f"{source.title}"
                    )

                lines.append("")

    else:

        lines.append(
            "Insufficient verified evidence found."
        )

    lines.append("")

    # ========================================================
    # KEY STATISTICS
    # ========================================================

    lines.append(
        "## Key Statistics"
    )

    if report.key_statistics:

        lines.append(
            "| Statistic | Value | Context |"
        )

        lines.append(
            "|-----------|-------|---------|"
        )

        for stat in (
            report.key_statistics
        ):

            label = (
                str(stat.label)
                .replace("|", "/")
                .replace("\n", " ")
            )

            value = (
                str(stat.value)
                .replace("|", "/")
                .replace("\n", " ")
            )

            context = (
                str(stat.context)
                .replace("|", "/")
                .replace("\n", " ")
            )

            lines.append(
                f"| {label} | "
                f"{value} | "
                f"{context} |"
            )

    else:

        lines.append(
            "No verifiable statistics were found."
        )

    lines.append("")

    # ========================================================
    # FUTURE OUTLOOK
    # ========================================================

    lines.append(
        "## Future Outlook"
    )

    lines.append(
        report.future_outlook
        or
        "Insufficient verified evidence found."
    )

    lines.append("")

    # ========================================================
    # RECOMMENDATIONS
    # ========================================================

    lines.append(
        "## Recommendations"
    )

    lines.append(
        report.recommendations
        or
        "Insufficient verified evidence found."
    )

    lines.append("")

    # ========================================================
    # LIMITATIONS
    # ========================================================

    lines.append(
        "## Limitations"
    )

    lines.append(
        report.limitations
        or
        (
            "Not enough evidence was available "
            "to fully answer all research questions."
        )
    )

    lines.append("")

    # ========================================================
    # CONCLUSION
    # ========================================================

    lines.append(
        "## Conclusion"
    )

    lines.append(
        report.conclusion
        or
        "Insufficient verified evidence found."
    )

    lines.append("")

    # ========================================================
    # REFERENCES
    # ========================================================

    lines.append(
        "## References"
    )

    if report.references:

        for reference in (
            report.references
        ):

            lines.append(
                format_ieee_reference_text(
                    reference
                )
            )

            lines.append("")

    else:

        lines.append(
            "No verified references were collected."
        )

    lines.append("")

    # ========================================================
    # APPENDIX
    #
    # This is the ONLY place where `lines.append()` is used
    # for the Appendix.
    # ========================================================

    lines.append(
        "## Appendix"
    )

    if report.appendix:

        lines.append(
            "| Title | Domain | Status | Characters | Retrieved | Source |"
        )

        lines.append(
            "|-------|--------|--------|------------|-----------|--------|"
        )

        for entry in report.appendix:

            retrieved = (
                entry.retrieved_at.strftime(
                    "%Y-%m-%d"
                )
                if entry.retrieved_at
                else "Unknown"
            )

            title = (
                (entry.title or "")
                .replace("|", "/")
                .replace("\n", " ")
                .strip()
            )

            if len(title) > 100:

                title = (
                    title[:100].rstrip()
                    + "..."
                )

            domain = (
                (entry.domain or "Unknown")
                .replace("|", "/")
                .replace("\n", " ")
                .strip()
            )

            status = (
                entry.status
                or "Unknown"
            )

            source_link = (
                f"[Open ↗]({entry.url})"
                if entry.url
                else "-"
            )

            lines.append(
                f"| {title} | "
                f"{domain} | "
                f"{status} | "
                f"{entry.characters} | "
                f"{retrieved} | "
                f"{source_link} |"
            )

    else:

        lines.append(
            "No webpages were processed."
        )

    lines.append("")

    return "\n".join(
        lines
    )