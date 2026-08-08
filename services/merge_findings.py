"""
services/merge_findings.py

Merge multiple OrganizedFindingsOutput objects into one.

Each Research Organization Agent processes one evidence package.
This module combines their outputs into a single object for the
Verifier Agent.

No LLM calls.
Pure deterministic Python.
"""

from __future__ import annotations

from typing import List

from services.schemas import (
    OrganizedFinding,
    OrganizedFindingsOutput,
)


def merge_findings(
    outputs: List[OrganizedFindingsOutput],
) -> OrganizedFindingsOutput:
    """
    Merge findings coming from multiple Research Agent executions.

    Duplicate findings are removed based on:
        - research question
        - summary

    Source IDs are merged.
    """

    merged = OrganizedFindingsOutput()

    seen: dict[tuple[str, str], OrganizedFinding] = {}

    for output in outputs:

        if output is None:
            continue

        for finding in output.findings:

            key = (
                finding.research_question.strip().lower(),
                finding.summary.strip().lower(),
            )

            # --------------------------------------------
            # First occurrence
            # --------------------------------------------

            if key not in seen:

                seen[key] = OrganizedFinding(
                    research_question=finding.research_question,
                    summary=finding.summary,
                    evidence=finding.evidence,
                    source_ids=list(dict.fromkeys(finding.source_ids)),
                )

                continue

            # --------------------------------------------
            # Merge evidence
            # --------------------------------------------

            existing = seen[key]

            if (
                finding.evidence
                and finding.evidence not in existing.evidence
            ):
                existing.evidence += "\n\n" + finding.evidence

            # --------------------------------------------
            # Merge source IDs
            # --------------------------------------------

            existing.source_ids = list(
                dict.fromkeys(
                    existing.source_ids + finding.source_ids
                )
            )

    merged.findings = list(seen.values())

    return merged