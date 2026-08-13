from datetime import datetime

from services.report_validator import (
    validate_report,
)

from services.schemas import (
    AppendixEntry,
    KeyStatistic,
    ReportModel,
    ResearchFinding,
    SourceReference,
)


# ============================================================
# TEST DATA HELPERS
# ============================================================


def make_source(
    source_id: str = "P1",
    ref_number: int = 1,
    url: str = "https://example.com/source",
) -> SourceReference:

    return SourceReference(
        source_id=source_id,
        title="Example Source",
        url=url,
        domain="example.com",
        source_type="webpage",
        retrieved_at=datetime.utcnow(),
        characters=100,
        ref_number=ref_number,
    )


def make_finding(
    source=None,
    question: str = "Question 1",
) -> ResearchFinding:

    return ResearchFinding(
        question=question,
        finding="The finding is supported by the source.",
        evidence="The source contains supporting evidence.",
        analysis="The evidence supports the finding.",
        confidence="High",
        sources=(
            [source]
            if source
            else []
        ),
    )


def make_valid_report() -> ReportModel:

    source = make_source()

    finding = make_finding(
        source=source
    )

    return ReportModel(
        title="AI Research Report",
        topic="Electric Vehicles",

        status="COMPLETED",

        planned_question_count=1,

        answered_question_count=1,

        unanswered_questions=[],

        toc=[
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
        ],

        executive_summary=(
            "This report summarizes the verified research findings."
        ),

        research_objectives=(
            "The research evaluates the assigned topic."
        ),

        research_questions=[
            "Question 1",
        ],

        methodology=(
            "Evidence was collected, organized, and independently verified."
        ),

        findings=[
            finding,
        ],

        key_statistics=[
            KeyStatistic(
                label="Example",
                value="10%",
                context="Example statistic.",
            )
        ],

        future_outlook=(
            "The available evidence indicates a measurable future trend."
        ),

        recommendations=(
            "Organizations should consider the evidence when planning."
        ),

        limitations=(
            "The report is limited to the supplied evidence."
        ),

        conclusion=(
            "The evidence supports the reported finding."
        ),

        references=[
            source,
        ],

        appendix=[
            AppendixEntry(
                title="Example Source",
                domain="example.com",
                url="https://example.com/source",
                status="Success",
                characters=100,
                retrieved_at=datetime.utcnow(),
                source_id="P1",
            )
        ],
    )


def make_markdown() -> str:

    return """
# AI Research Report: Electric Vehicles

## Executive Summary

This report summarizes the verified research findings.

## Research Objectives

The research evaluates the assigned topic.

## Research Questions

- Question 1

## Methodology

Evidence was collected, organized, and independently verified.

## Main Findings

### Finding 1: Question 1

The finding is supported by the source.

## Key Statistics

| Statistic | Value | Context |
|-----------|-------|---------|
| Example | 10% | Example statistic. |

## Future Outlook

The available evidence indicates a measurable future trend.

## Recommendations

Organizations should consider the evidence when planning.

## Limitations

The report is limited to the supplied evidence.

## Conclusion

The evidence supports the reported finding.

## References

[1]
Title: Example Source
Domain: example.com
URL: https://example.com/source
Retrieved: 2026-08-12

## Appendix

| Title | Domain | Status | Characters | Retrieved | Source |
|-------|--------|--------|------------|-----------|--------|
| Example Source | example.com | Success | 100 | 2026-08-12 | Open |
"""


# ============================================================
# VALID REPORT
# ============================================================


def test_valid_report_passes():

    report = make_valid_report()

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is True
    assert result.issues == []


# ============================================================
# SOURCE ID VALIDATION
# ============================================================


def test_invalid_source_id_fails():

    report = make_valid_report()

    report.findings[0].sources[0].source_id = (
        "INVALID"
    )

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "invalid source id"
        in issue.lower()
        for issue in result.issues
    )


def test_source_id_must_be_python_style():

    report = make_valid_report()

    report.findings[0].sources[0].source_id = (
        "P0"
    )

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "invalid source id"
        in issue.lower()
        for issue in result.issues
    )


# ============================================================
# URL SECURITY
# ============================================================


def test_javascript_url_is_rejected():

    report = make_valid_report()

    report.references[0].url = (
        "javascript:alert(1)"
    )

    report.findings[0].sources[0].url = (
        "javascript:alert(1)"
    )

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "unsafe or invalid url"
        in issue.lower()
        for issue in result.issues
    )


def test_file_url_is_rejected():

    report = make_valid_report()

    report.references[0].url = (
        "file:///C:/secret.txt"
    )

    report.findings[0].sources[0].url = (
        "file:///C:/secret.txt"
    )

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False


def test_data_url_is_rejected():

    report = make_valid_report()

    report.references[0].url = (
        "data:text/html,<script>alert(1)</script>"
    )

    report.findings[0].sources[0].url = (
        "data:text/html,<script>alert(1)</script>"
    )

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False


# ============================================================
# REFERENCE INTEGRITY
# ============================================================


def test_duplicate_reference_url_fails():

    report = make_valid_report()

    report.references.append(
        make_source(
            source_id="P2",
            ref_number=2,
            url="https://example.com/source",
        )
    )

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "duplicate reference url"
        in issue.lower()
        for issue in result.issues
    )


def test_reference_numbers_must_be_contiguous():

    report = make_valid_report()

    report.references[0].ref_number = 3

    report.findings[0].sources[0].ref_number = 3

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "contiguous"
        in issue.lower()
        for issue in result.issues
    )


def test_missing_reference_fails():

    report = make_valid_report()

    report.references = []

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "missing from the final references"
        in issue.lower()
        for issue in result.issues
    )


def test_unused_reference_fails():

    report = make_valid_report()

    unused_source = make_source(
        source_id="P2",
        ref_number=2,
        url="https://example.org/unused",
    )

    report.references.append(
        unused_source
    )

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "not used by any finding"
        in issue.lower()
        for issue in result.issues
    )


# ============================================================
# QUESTION COUNT VALIDATION
# ============================================================


def test_planned_question_count_mismatch_fails():

    report = make_valid_report()

    report.planned_question_count = 5

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "planned question count mismatch"
        in issue.lower()
        for issue in result.issues
    )


def test_answered_question_count_mismatch_fails():

    report = make_valid_report()

    report.answered_question_count = 0

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "answered question count mismatch"
        in issue.lower()
        for issue in result.issues
    )


# ============================================================
# QUESTION STATUS CONSISTENCY
# ============================================================


def test_completed_report_cannot_have_unanswered_questions():

    report = make_valid_report()

    report.status = "COMPLETED"

    report.unanswered_questions = [
        "Question 2"
    ]

    report.planned_question_count = 2

    report.answered_question_count = 1

    report.research_questions.append(
        "Question 2"
    )

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "completed but contains unanswered"
        in issue.lower()
        for issue in result.issues
    )


def test_completed_report_requires_all_questions_answered():

    report = make_valid_report()

    report.status = "COMPLETED"

    report.planned_question_count = 2

    report.answered_question_count = 1

    report.research_questions.append(
        "Question 2"
    )

    report.unanswered_questions = [
        "Question 2"
    ]

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False


def test_warning_status_without_warning_fails():

    report = make_valid_report()

    report.status = (
        "COMPLETED_WITH_WARNINGS"
    )

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "no reported coverage warning"
        in issue.lower()
        for issue in result.issues
    )


def test_failed_report_with_findings_fails():

    report = make_valid_report()

    report.status = "FAILED"

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "marked failed"
        in issue.lower()
        for issue in result.issues
    )


# ============================================================
# FINDING INTEGRITY
# ============================================================


def test_finding_with_unknown_question_fails():

    report = make_valid_report()

    report.findings[0].question = (
        "Unknown question"
    )

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "was not in the planner output"
        in issue.lower()
        for issue in result.issues
    )


def test_finding_without_source_fails():

    report = make_valid_report()

    report.findings[0].sources = []

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "has no supporting sources"
        in issue.lower()
        for issue in result.issues
    )


def test_invalid_confidence_fails():

    report = make_valid_report()

    report.findings[0].confidence = (
        "Very High"
    )

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "invalid confidence"
        in issue.lower()
        for issue in result.issues
    )


# ============================================================
# MARKDOWN VALIDATION
# ============================================================


def test_missing_required_heading_fails():

    report = make_valid_report()

    markdown = make_markdown().replace(
        "## References",
        "",
    )

    result = validate_report(
        report,
        markdown,
    )

    assert result.ok is False

    assert any(
        "missing required section"
        in issue.lower()
        for issue in result.issues
    )


def test_banned_reasoning_phrase_fails():

    report = make_valid_report()

    markdown = (
        make_markdown()
        + "\n\n"
        + "Let me think about this."
    )

    result = validate_report(
        report,
        markdown,
    )

    assert result.ok is False

    assert any(
        "leaked reasoning"
        in issue.lower()
        for issue in result.issues
    )


# ============================================================
# APPENDIX VALIDATION
# ============================================================


def test_appendix_unsafe_url_fails():

    report = make_valid_report()

    report.appendix[0].url = (
        "javascript:alert(1)"
    )

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "appendix contains"
        in issue.lower()
        for issue in result.issues
    )


def test_negative_appendix_character_count_fails():

    report = make_valid_report()

    report.appendix[0].characters = -1

    result = validate_report(
        report,
        make_markdown(),
    )

    assert result.ok is False

    assert any(
        "negative character count"
        in issue.lower()
        for issue in result.issues
    )