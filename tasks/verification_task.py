"""
tasks/verification_task.py

Creates the verification task.

The Verifier receives organized findings produced by the Research
Organization Agent and validates them.

The Verifier NEVER performs research.

The Verifier NEVER searches the web.

It only validates, cleans, merges, and assigns confidence.

The output is parsed directly into VerifiedFindingsOutput via
CrewAI's output_pydantic.
"""

from __future__ import annotations

from crewai import Agent, Task

from services.schemas import (
    OrganizedFindingsOutput,
    VerifiedFindingsOutput,
)


def build_verification_task(
    agent: Agent,
    organized_findings: OrganizedFindingsOutput,
) -> Task:

    findings_text = "\n\n".join(
        f"""
Research Question:
{finding.research_question}

Summary:
{finding.summary}

Evidence:
{finding.evidence}

Source IDs:
{", ".join(finding.source_ids)}
"""
        for finding in organized_findings.findings
    ) or "No organized findings were produced."

    return Task(
        agent=agent,
        output_pydantic=VerifiedFindingsOutput,
        description=f"""
You are the Research Verification Agent.

Research has already been completed.

The findings below were organized from deterministic evidence.

Your ONLY responsibility is to verify them.

======================================================================
ORGANIZED FINDINGS
======================================================================

{findings_text}

======================================================================
YOUR RESPONSIBILITIES
======================================================================

For every finding:

• Verify that the evidence supports the finding.

• Remove duplicate findings.

• Remove irrelevant findings.

• Remove advertisements.

• Remove cookie notices.

• Remove navigation text.

Preserve exactly:

• statistics

• dates

• company names

• product names

Never invent:

• facts

• evidence

• Source IDs

Source IDs in your output MUST be a subset of the original
Source IDs.

Never add new Source IDs.

Never write URLs.

Never write titles.

Never write domains.

======================================================================
CONFIDENCE
======================================================================

Assign one value only.

High

Medium

Low

High

- Multiple supporting Source IDs
- Strong evidence

Medium

- One clear supporting source

Low

- Weak evidence
- Missing evidence
- No Source IDs

======================================================================
OUTPUT LIMITS
======================================================================

Return NO MORE than the number of findings provided.

Keep finding under 2 sentences.

Keep evidence under 2 sentences.

Keep analysis under 2 sentences.

Entire response must remain under 900 words.

======================================================================
OUTPUT FORMAT
======================================================================

Return findings.

Each finding contains exactly

research_question

finding

evidence

analysis

confidence

source_ids

======================================================================
IMPORTANT
======================================================================

Return ONLY a valid VerifiedFindingsOutput object.

Do NOT output markdown.

Do NOT output explanations.

Do NOT output notes.

Do NOT output comments.

Do NOT output introductions.

Do NOT output conclusions.

Do NOT output recommendations.

Do NOT output reasoning.

Do NOT output planning text.

Do NOT output chain-of-thought.

The response must be directly parseable into the
VerifiedFindingsOutput schema.
""",
        expected_output="""
Return ONLY a valid VerifiedFindingsOutput object.

Each finding contains

- research_question
- finding
- evidence
- analysis
- confidence
- source_ids

Return valid structured output only.
""",
    )