"""
services/report_builder.py

Assembles the final, structured ReportModel from:

  - the topic
  - the Writer's narrative prose (WriterNarrative)
  - the Verifier's structured findings (List[VerifiedFinding], citing
    evidence by Source ID only)
  - the original ResearchBundle (for resolving Source IDs -> real
    metadata, and for building References + Appendix)

This is the one place where LLM output and deterministic evidence are
combined. No LLM call happens here. References and the Appendix are
built ENTIRELY from the ResearchBundle -- the Writer never sees or
produces them.

`render_markdown()` then turns the ReportModel into the same Markdown
shape the pipeline's existing PDF/DOCX generators already know how to
render (via services/report_formatter.parse_markdown_report), so
those renderers don't need to be rewritten.
"""

from __future__ import annotations

from typing import List

from services.reference_formatter import (
    build_appendix,
    build_evidence_index,
    build_reference_list,
    format_ieee_reference_text,
    format_citations,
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


def build_report_model(
    topic: str,
    verified_findings: List[VerifiedFinding],
    narrative: WriterNarrative,
    bundle: ResearchBundle,
) -> ReportModel:
    """
    Combine LLM narrative + verified findings + deterministic evidence
    into one ReportModel.
    """

    evidence_index = build_evidence_index(bundle)

    resolved_findings: List[ResearchFinding] = []

    for vf in verified_findings:

        sources = resolve_source_ids(
            vf.source_ids,
            evidence_index,
        )

        confidence = vf.confidence if sources else "Low"

        finding_text = vf.finding

        if not sources and "insufficient" not in finding_text.lower():
            finding_text += " (Insufficient verified evidence found.)"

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

    references = build_reference_list(
        [finding.sources for finding in resolved_findings],
        bundle,
    )

    # Stamp every source with its final IEEE reference number.
    ref_number_by_url = {
        reference.url: reference.ref_number
        for reference in references
    }

    for finding in resolved_findings:
        for source in finding.sources:
            source.ref_number = ref_number_by_url.get(
                source.url,
                0,
            )

    appendix = build_appendix(bundle)

    research_questions = list(
        dict.fromkeys(
            vf.research_question
            for vf in verified_findings
            if vf.research_question
        )
    )

    return ReportModel(
        title=f"AI Research Report: {topic}",
        topic=topic,
        toc=SECTION_ORDER,
        executive_summary=narrative.executive_summary,
        research_objectives=narrative.research_objectives,
        research_questions=research_questions,
        methodology=narrative.methodology,
        findings=resolved_findings,
        key_statistics=narrative.key_statistics,
        future_outlook=narrative.future_outlook,
        recommendations=narrative.recommendations,
        limitations=narrative.limitations,
        conclusion=narrative.conclusion,
        references=references,
        appendix=appendix,
    )

def cite(sources):
    """
    Convert a list of SourceReference objects into IEEE-style citations.

    Example

    [1]

    [1][3]

    [2][5][7]
    """

    return format_citations(sources)
def render_markdown(report: ReportModel) -> str:
    """
    Render a ReportModel to Markdown, in the shape the existing
    PDF/DOCX generators (via report_formatter.parse_markdown_report)
    already know how to render: '#' title, '##' sections, '|' tables,
    '-' bullets.
    """

    lines: List[str] = []

    # ---------------------------------------------------------
    # Cover
    # ---------------------------------------------------------

    lines.append(f"# {report.title}")
    lines.append("")

    lines.append(f"Research Topic: {report.topic}")
    lines.append(
        f"Generated Date: {report.generated_at.strftime('%Y-%m-%d')}"
    )
    lines.append("Prepared By: AI Research Agent")
    lines.append("")

    # ---------------------------------------------------------
    # Table of Contents
    # ---------------------------------------------------------

    lines.append("## Table of Contents")

    for i, section in enumerate(report.toc, start=1):
        lines.append(f"- {i}. {section}")

    lines.append("")

    # ---------------------------------------------------------
    # Executive Summary
    # ---------------------------------------------------------

    lines.append("## Executive Summary")

    summary = (
        report.executive_summary
        or
        "Insufficient verified evidence found."
    )

    if report.findings:
        summary += " " + cite(report.findings[0].sources)

    lines.append(summary)
    lines.append("")

    # ---------------------------------------------------------
    # Research Objectives
    # ---------------------------------------------------------

    lines.append("## Research Objectives")

    objectives = (
        report.research_objectives
        or
        "Insufficient verified evidence found."
    )

    if report.findings:
        objectives += " " + cite(report.findings[0].sources)

    lines.append(objectives)
    lines.append("")

    # ---------------------------------------------------------
    # Research Questions
    # ---------------------------------------------------------

    lines.append("## Research Questions")

    if report.research_questions:

        for question in report.research_questions:

            lines.append(f"- {question}")

    else:

        lines.append("No research questions were answered.")

    lines.append("")

    # ---------------------------------------------------------
    # Methodology
    # ---------------------------------------------------------

    lines.append("## Methodology")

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

    if report.references:
        methodology += " " + cite(report.references)

    lines.append(methodology)
    lines.append("")
        # ---------------------------------------------------------
    # Main Findings
    # ---------------------------------------------------------

    lines.append("## Main Findings")

    if report.findings:

        for index, finding in enumerate(report.findings, start=1):

            lines.append(f"### Finding {index}: {finding.question}")
            lines.append("")

            # ---------------- Finding ----------------

            lines.append("**Finding**")

            lines.append(
                f"{finding.finding} {cite(finding.sources)}"
            )

            lines.append("")

            # ---------------- Evidence ----------------

            lines.append("**Evidence**")

            lines.append(
                f"{finding.evidence} {cite(finding.sources)}"
            )

            lines.append("")

            # ---------------- Analysis ----------------

            lines.append("**Analysis**")

            lines.append(
                f"{finding.analysis} {cite(finding.sources)}"
            )

            lines.append("")

            # ---------------- Confidence ----------------

            lines.append(
                f"**Confidence:** {finding.confidence}"
            )

            lines.append("")

            # ---------------- Sources ----------------

            if finding.sources:

                lines.append("**Sources Used**")

                for source in finding.sources:

                    lines.append(
                        f"- [{source.ref_number}] {source.title}"
                    )

                lines.append("")

    else:

        lines.append(
            "Insufficient verified evidence found."
        )

    lines.append("")

        # ---------------------------------------------------------
    # Key Statistics
    # ---------------------------------------------------------

    lines.append("## Key Statistics")

    if report.key_statistics:

        lines.append("| Statistic | Value | Context |")
        lines.append("|-----------|-------|---------|")

        for stat in report.key_statistics:

            lines.append(
                f"| {stat.label} | {stat.value} | {stat.context} |"
            )

    else:

        lines.append(
            "No verifiable statistics were found."
        )

    lines.append("")

    # ---------------------------------------------------------
    # Future Outlook
    # ---------------------------------------------------------

    lines.append("## Future Outlook")

    future = (
        report.future_outlook
        or
        "Insufficient verified evidence found."
    )

    if report.findings:
        future += " " + cite(report.findings[-1].sources)

    lines.append(future)
    lines.append("")

    # ---------------------------------------------------------
    # Recommendations
    # ---------------------------------------------------------

    lines.append("## Recommendations")

    recommendation = (
        report.recommendations
        or
        "Insufficient verified evidence found."
    )

    if report.findings:
        recommendation += " " + cite(report.findings[-1].sources)

    lines.append(recommendation)
    lines.append("")

    # ---------------------------------------------------------
    # Limitations
    # ---------------------------------------------------------

    lines.append("## Limitations")

    lines.append(
        report.limitations
        or
        "Not enough evidence was available to fully answer all research questions."
    )

    lines.append("")

    # ---------------------------------------------------------
    # Conclusion
    # ---------------------------------------------------------

    lines.append("## Conclusion")

    conclusion = (
        report.conclusion
        or
        "Insufficient verified evidence found."
    )

    if report.findings:
        conclusion += " " + cite(report.findings[-1].sources)

    lines.append(conclusion)

    lines.append("")

    # ---------------------------------------------------------
    # References
    # ---------------------------------------------------------

    lines.append("## References")

    if report.references:

        for ref in report.references:

            lines.append(
                format_ieee_reference_text(ref)
            )

            lines.append("")

    else:

        lines.append(
            "No verified references were collected."
        )

    lines.append("")

    # ---------------------------------------------------------
    # Appendix
    # ---------------------------------------------------------

    lines.append("## Appendix")

    if report.appendix:

        lines.append(
            "| Title | Domain | URL | Status | Characters | Retrieved |"
        )

        lines.append(
            "|------|--------|-----|--------|------------|-----------|"
        )

        for entry in report.appendix:

            retrieved = (
                entry.retrieved_at.strftime("%Y-%m-%d")
                if entry.retrieved_at
                else "Unknown"
            )

            title = (
                (entry.title or "")
                .replace("|", "/")
                .replace("\n", " ")[:80]
            )

            lines.append(
                f"| {title} | "
                f"{entry.domain} | "
                f"{entry.url} | "
                f"{entry.status} | "
                f"{entry.characters} | "
                f"{retrieved} |"
            )

    else:

        lines.append(
            "No webpages were processed."
        )

    lines.append("")

    return "\n".join(lines)