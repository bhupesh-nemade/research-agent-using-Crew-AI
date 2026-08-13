"""
services/report_validator.py

Deterministic validation of the final ReportModel and its Markdown
representation before rendering to PDF, DOCX, or HTML.

This validator enforces two categories of rules:

1. Narrative quality checks
   - leaked reasoning/planning text
   - missing required sections
   - unfinished narrative fields
   - duplicated paragraphs

2. Structural/security integrity checks
   - report status consistency
   - planned/answered/unanswered question consistency
   - finding source integrity
   - Source ID integrity
   - reference URL safety
   - duplicate references
   - references must correspond to cited finding sources
   - appendix consistency

No LLM calls are made here.

This is a deterministic trust boundary between the structured
research pipeline and the document renderers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List
from urllib.parse import urlparse

from services.schemas import ReportModel


# ============================================================
# BANNED NARRATIVE PHRASES
# ============================================================

BANNED_PHRASES = [
    "the user wants",
    "let me ",
    "let's think",
    "i should ",
    "now i ",
    "now, i ",
    "wait,",
    "wait -",
    "as an ai",
    "i need to ",
    "my task is",
    "chain of thought",
    "here is the report",
    "here's the report",
]


# ============================================================
# REQUIRED REPORT HEADINGS
# ============================================================

REQUIRED_HEADINGS = [
    "## Executive Summary",
    "## Research Objectives",
    "## Research Questions",
    "## Methodology",
    "## Main Findings",
    "## Key Statistics",
    "## Future Outlook",
    "## Recommendations",
    "## Limitations",
    "## Conclusion",
    "## References",
    "## Appendix",
]


# ============================================================
# NARRATIVE FIELDS
# ============================================================

NARRATIVE_FIELDS = [
    "executive_summary",
    "research_objectives",
    "methodology",
    "future_outlook",
    "recommendations",
    "limitations",
    "conclusion",
]


# ============================================================
# VALID STATUS VALUES
# ============================================================

VALID_REPORT_STATUSES = {
    "COMPLETED",
    "COMPLETED_WITH_WARNINGS",
    "FAILED",
}


# ============================================================
# VALID VERIFICATION STATES
# ============================================================

VALID_VERIFICATION_STATUSES = {
    "SUPPORTED",
    "PARTIALLY_SUPPORTED",
    "CONTRADICTED",
    "INSUFFICIENT_EVIDENCE",
}


# ============================================================
# VALID CONFIDENCE VALUES
# ============================================================

VALID_CONFIDENCE_VALUES = {
    "High",
    "Medium",
    "Low",
}


# ============================================================
# VALID SOURCE ID FORMAT
# ============================================================

SOURCE_ID_PATTERN = re.compile(
    r"^P[1-9][0-9]*$"
)


# ============================================================
# VALID URL SCHEMES
# ============================================================

ALLOWED_URL_SCHEMES = {
    "http",
    "https",
}


# ============================================================
# RESULT
# ============================================================

@dataclass
class ValidationResult:
    ok: bool
    issues: List[str] = field(
        default_factory=list
    )


# ============================================================
# HELPERS
# ============================================================

def _normalize_question(
    question: str,
) -> str:
    """
    Normalize a research question for deterministic comparison.
    """

    return " ".join(
        (question or "").split()
    ).strip().lower()


def _is_safe_url(
    url: str,
) -> bool:
    """
    Validate that a reference URL is an absolute HTTP(S) URL.

    javascript:, file:, data:, and other dangerous schemes are
    rejected.
    """

    if not url:
        return False

    try:

        parsed = urlparse(
            url.strip()
        )

    except Exception:
        return False

    if (
        parsed.scheme.lower()
        not in ALLOWED_URL_SCHEMES
    ):
        return False

    if not parsed.netloc:
        return False

    return True


# ============================================================
# MAIN VALIDATOR
# ============================================================

def validate_report(
    report: ReportModel,
    markdown: str,
) -> ValidationResult:

    issues: List[str] = []

    # ========================================================
    # 1. BASIC MARKDOWN VALIDATION
    # ========================================================

    lower_markdown = (
        markdown.lower()
    )

    # --------------------------------------------------------
    # No leaked reasoning / planning text.
    # --------------------------------------------------------

    for phrase in BANNED_PHRASES:

        if phrase in lower_markdown:

            issues.append(
                (
                    "Leaked reasoning/planning text "
                    f"detected: '{phrase.strip()}'"
                )
            )

    # --------------------------------------------------------
    # Required headings.
    # --------------------------------------------------------

    for heading in REQUIRED_HEADINGS:

        if heading not in markdown:

            issues.append(
                f"Missing required section: {heading}"
            )

    # ========================================================
    # 2. NARRATIVE QUALITY
    # ========================================================

    # --------------------------------------------------------
    # Unfinished narrative fields.
    # --------------------------------------------------------

    for field_name in NARRATIVE_FIELDS:

        text = (
            getattr(
                report,
                field_name,
                "",
            )
            or ""
        ).strip()

        if (
            text
            and len(text) > 40
            and text[-1]
            not in ".!?\"'"
        ):

            issues.append(
                (
                    f"'{field_name}' looks unfinished "
                    "(doesn't end with punctuation)"
                )
            )

    # --------------------------------------------------------
    # Duplicate paragraphs.
    # --------------------------------------------------------

    paragraphs = [
        paragraph.strip()
        for paragraph in re.split(
            r"\n\s*\n",
            markdown,
        )
        if len(
            paragraph.strip()
        ) > 60
    ]

    seen_paragraphs = set()

    for paragraph in paragraphs:

        normalized = " ".join(
            paragraph.lower().split()
        )

        if normalized in seen_paragraphs:

            issues.append(
                "Duplicated paragraph detected "
                "in report body"
            )

            break

        seen_paragraphs.add(
            normalized
        )

    # ========================================================
    # 3. REPORT STATUS VALIDATION
    # ========================================================

    if (
        report.status
        not in VALID_REPORT_STATUSES
    ):

        issues.append(
            (
                "Invalid report status: "
                f"{report.status}"
            )
        )

    # --------------------------------------------------------
    # Planned question count.
    # --------------------------------------------------------

    actual_planned_count = len(
        report.research_questions
    )

    if (
        report.planned_question_count
        != actual_planned_count
    ):

        issues.append(
            (
                "Planned question count mismatch: "
                f"model={report.planned_question_count}, "
                f"actual={actual_planned_count}"
            )
        )

    # --------------------------------------------------------
    # Answered question count.
    # --------------------------------------------------------

    unanswered_keys = {
        _normalize_question(
            question
        )
        for question
        in report.unanswered_questions
    }

    actual_answered_count = (
        actual_planned_count
        - len(unanswered_keys)
    )

    if (
        report.answered_question_count
        != actual_answered_count
    ):

        issues.append(
            (
                "Answered question count mismatch: "
                f"model={report.answered_question_count}, "
                f"actual={actual_answered_count}"
            )
        )

    # ========================================================
    # 4. QUESTION INTEGRITY
    # ========================================================

    planned_question_keys = {
        _normalize_question(
            question
        )
        for question
        in report.research_questions
    }

    # --------------------------------------------------------
    # Duplicate planned questions.
    # --------------------------------------------------------

    if (
        len(planned_question_keys)
        != len(report.research_questions)
    ):

        issues.append(
            "Duplicate research questions detected."
        )

    # --------------------------------------------------------
    # Unanswered questions must belong to Planner questions.
    # --------------------------------------------------------

    for question in report.unanswered_questions:

        normalized = _normalize_question(
            question
        )

        if normalized not in planned_question_keys:

            issues.append(
                (
                    "Unanswered question is not present "
                    "in the planned research questions: "
                    f"'{question[:120]}'"
                )
            )

    # ========================================================
    # 5. FINDING INTEGRITY
    # ========================================================

    answered_finding_questions: set[str] = set()

    referenced_source_urls: set[str] = set()

    referenced_source_ids: set[str] = set()

    for finding in report.findings:

        finding_question_key = (
            _normalize_question(
                finding.question
            )
        )

        # ----------------------------------------------------
        # Finding must correspond to a planned question.
        # ----------------------------------------------------

        if (
            finding_question_key
            not in planned_question_keys
        ):

            issues.append(
                (
                    "Finding references a research question "
                    "that was not in the Planner output: "
                    f"'{finding.question[:120]}'"
                )
            )

        answered_finding_questions.add(
            finding_question_key
        )

        # ----------------------------------------------------
        # Verification data.
        # ----------------------------------------------------

        if (
            finding.confidence
            not in VALID_CONFIDENCE_VALUES
        ):

            issues.append(
                (
                    f"Invalid confidence value for finding "
                    f"'{finding.question[:60]}': "
                    f"{finding.confidence}"
                )
            )

        # ----------------------------------------------------
        # Every published finding must have a supporting source
        # unless explicitly identified as insufficient.
        # ----------------------------------------------------

        if (
            not finding.sources
            and
            "insufficient"
            not in finding.finding.lower()
        ):

            issues.append(
                (
                    f"Finding '{finding.question[:60]}' "
                    "has no supporting sources"
                )
            )

        # ----------------------------------------------------
        # Source metadata integrity.
        # ----------------------------------------------------

        finding_urls: set[str] = set()

        for source in finding.sources:

            source_id = (
                source.source_id.strip()
                if source.source_id
                else ""
            )

            if not SOURCE_ID_PATTERN.match(
                source_id
            ):

                issues.append(
                    (
                        "Invalid Source ID on finding "
                        f"'{finding.question[:60]}': "
                        f"'{source_id}'"
                    )
                )

            if not _is_safe_url(
                source.url
            ):

                issues.append(
                    (
                        "Unsafe or invalid URL on source "
                        f"'{source.title[:60]}': "
                        f"'{source.url}'"
                    )
                )

            if source.url in finding_urls:

                issues.append(
                    (
                        "Duplicate source URL within finding: "
                        f"{source.url}"
                    )
                )

            finding_urls.add(
                source.url
            )

            referenced_source_urls.add(
                source.url
            )

            referenced_source_ids.add(
                source_id
            )

            if source.ref_number <= 0:

                issues.append(
                    (
                        "Source is missing a valid reference "
                        f"number: {source.title[:60]}"
                    )
                )

    # --------------------------------------------------------
    # Every unanswered question should not have a published
    # verified finding.
    # --------------------------------------------------------

    overlap = (
        answered_finding_questions
        & unanswered_keys
    )

    if overlap:

        issues.append(
            (
                "A question is simultaneously marked "
                "answered and unanswered."
            )
        )

    # ========================================================
    # 6. REFERENCE INTEGRITY
    # ========================================================

    reference_urls: set[str] = set()

    reference_numbers: set[int] = set()

    for reference in report.references:

        # ----------------------------------------------------
        # Reference URL.
        # ----------------------------------------------------

        if not _is_safe_url(
            reference.url
        ):

            issues.append(
                (
                    "Reference has an unsafe or invalid URL: "
                    f"{reference.url}"
                )
            )

        # ----------------------------------------------------
        # Duplicate references.
        # ----------------------------------------------------

        if reference.url in reference_urls:

            issues.append(
                (
                    "Duplicate reference URL detected: "
                    f"{reference.url}"
                )
            )

        reference_urls.add(
            reference.url
        )

        # ----------------------------------------------------
        # Reference number.
        # ----------------------------------------------------

        if reference.ref_number <= 0:

            issues.append(
                (
                    "Reference has invalid reference number: "
                    f"{reference.ref_number}"
                )
            )

        if (
            reference.ref_number
            in reference_numbers
        ):

            issues.append(
                (
                    "Duplicate reference number detected: "
                    f"{reference.ref_number}"
                )
            )

        reference_numbers.add(
            reference.ref_number
        )

        # ----------------------------------------------------
        # Source ID format.
        # ----------------------------------------------------

        if not SOURCE_ID_PATTERN.match(
            reference.source_id.strip()
        ):

            issues.append(
                (
                    "Invalid Source ID on reference: "
                    f"{reference.source_id}"
                )
            )

    # --------------------------------------------------------
    # References should correspond to sources actually used
    # by findings.
    # --------------------------------------------------------

    unused_references = (
        reference_urls
        - referenced_source_urls
    )

    if unused_references:

        issues.append(
            (
                "References contain sources that are not used "
                "by any finding."
            )
        )

    # --------------------------------------------------------
    # Every cited finding source must appear in References.
    # --------------------------------------------------------

    missing_references = (
        referenced_source_urls
        - reference_urls
    )

    if missing_references:

        issues.append(
            (
                "Finding sources are missing from the final "
                "References section."
            )
        )

    # ========================================================
    # 7. REFERENCE NUMBER SEQUENCE
    # ========================================================

    if reference_numbers:

        expected_numbers = set(
            range(
                1,
                len(
                    reference_numbers
                ) + 1,
            )
        )

        if (
            reference_numbers
            != expected_numbers
        ):

            issues.append(
                (
                    "Reference numbers are not a contiguous "
                    "1..N sequence."
                )
            )

    # ========================================================
    # 8. APPENDIX INTEGRITY
    # ========================================================

    if report.appendix:

        for entry in report.appendix:

            if not _is_safe_url(
                entry.url
            ):

                issues.append(
                    (
                        "Appendix contains an unsafe or "
                        f"invalid URL: {entry.url}"
                    )
                )

            if not entry.status:

                issues.append(
                    (
                        "Appendix entry is missing status: "
                        f"{entry.title[:60]}"
                    )
                )

            if entry.characters < 0:

                issues.append(
                    (
                        "Appendix entry has negative character "
                        f"count: {entry.title[:60]}"
                    )
                )

    # ========================================================
    # 9. STATUS CONSISTENCY
    # ========================================================

    if report.status == "COMPLETED":

        if report.unanswered_questions:

            issues.append(
                (
                    "Report is marked COMPLETED but contains "
                    "unanswered research questions."
                )
            )

        if (
            report.answered_question_count
            != report.planned_question_count
        ):

            issues.append(
                (
                    "Report is marked COMPLETED but not all "
                    "planned questions are answered."
                )
            )

    elif report.status == "COMPLETED_WITH_WARNINGS":

        if (
            not report.unanswered_questions
            and
            report.answered_question_count
            == report.planned_question_count
        ):

            issues.append(
                (
                    "Report is marked COMPLETED_WITH_WARNINGS "
                    "but has no reported coverage warning."
                )
            )

    elif report.status == "FAILED":

        if report.findings:

            issues.append(
                (
                    "Report is marked FAILED but contains "
                    "published findings."
                )
            )

    # ========================================================
    # 10. MARKDOWN / REPORT STRUCTURE
    # ========================================================

    if report.references:

        if "## References" not in markdown:

            issues.append(
                "References exist in ReportModel but "
                "References section is missing from Markdown."
            )

    if report.appendix:

        if "## Appendix" not in markdown:

            issues.append(
                "Appendix exists in ReportModel but "
                "Appendix section is missing from Markdown."
            )

    # ========================================================
    # RESULT
    # ========================================================

    return ValidationResult(
        ok=(
            len(issues) == 0
        ),
        issues=issues,
    )