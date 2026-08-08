"""
services/report_validator.py

Validates a rendered report BEFORE it is turned into PDF/HTML/DOCX.

This only checks things regeneration can actually fix (leaked
reasoning, duplicated paragraphs, missing narrative sections) --
structural pieces that are built deterministically by
report_builder.py (References, Appendix, source attribution) are
verified too, but as a sanity check, since they can't drift once
built from the ResearchBundle in Python.

If validation fails, crews/research_crew.py re-runs the Writer stage
(not the whole pipeline) up to a small retry cap.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List

from services.schemas import ReportModel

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

NARRATIVE_FIELDS = [
    "executive_summary",
    "research_objectives",
    "methodology",
    "future_outlook",
    "recommendations",
    "limitations",
    "conclusion",
]


@dataclass
class ValidationResult:
    ok: bool
    issues: List[str] = field(default_factory=list)


def validate_report(report: ReportModel, markdown: str) -> ValidationResult:
    issues: List[str] = []

    lower_markdown = markdown.lower()

    # 1. No leaked reasoning / planning text.
    for phrase in BANNED_PHRASES:
        if phrase in lower_markdown:
            issues.append(f"Leaked reasoning/planning text detected: '{phrase.strip()}'")

    # 2. Every required section heading is present.
    for heading in REQUIRED_HEADINGS:
        if heading not in markdown:
            issues.append(f"Missing required section: {heading}")

    # 3. No unfinished sentences in narrative fields.
    for field_name in NARRATIVE_FIELDS:
        text = (getattr(report, field_name) or "").strip()
        if text and len(text) > 40 and text[-1] not in ".!?\"'":
            issues.append(f"'{field_name}' looks unfinished (doesn't end with punctuation)")

    # 4. No duplicated paragraphs.
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", markdown) if len(p.strip()) > 60]
    seen = set()
    for p in paragraphs:
        if p in seen:
            issues.append("Duplicated paragraph detected in report body")
            break
        seen.add(p)

    # 5. Every finding has a source, or explicitly says evidence was insufficient.
    for f in report.findings:
        if not f.sources and "insufficient" not in f.finding.lower():
            issues.append(f"Finding '{f.question[:60]}' has no supporting sources")

    # 6. Every reference has a URL.
    for ref in report.references:
        if not ref.url:
            issues.append(f"Reference '{ref.title[:60]}' is missing a URL")

    # 7. Appendix populated if any webpages were attempted.
    if report.appendix and not any(True for _ in report.appendix):
        issues.append("Appendix exists but has no entries")

    return ValidationResult(ok=len(issues) == 0, issues=issues)
