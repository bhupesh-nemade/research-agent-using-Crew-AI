"""
tasks/writing_task.py

Creates the narrative writing task.

The Writer:

- summarizes verified findings
- creates narrative report sections
- extracts supported statistics
- describes outlook, recommendations, and limitations

The Writer does NOT control:

- research question count
- answered question count
- unanswered question count
- references
- appendix
- source IDs

Those are controlled deterministically by Python.
"""

from __future__ import annotations

from typing import List

from crewai import Agent, Task

from services.schemas import (
    VerifiedFinding,
    WriterNarrative,
)


def build_writing_task(
    agent: Agent,
    topic: str,
    verified_findings: List[VerifiedFinding],
) -> Task:

    findings_text = "\n\n".join(
        (
            f"Research Question: "
            f"{finding.research_question}\n"
            f"Finding: "
            f"{finding.finding}\n"
            f"Evidence: "
            f"{finding.evidence}\n"
            f"Analysis: "
            f"{finding.analysis}\n"
            f"Confidence: "
            f"{finding.confidence}\n"
            f"Verification Status: "
            f"{finding.verification_status}\n"
            f"Sources cited: "
            f"{len(finding.source_ids)}"
        )
        for finding in verified_findings
    )

    if not findings_text:

        findings_text = (
            "(No verified findings were produced.)"
        )

    return Task(
        agent=agent,

        output_pydantic=WriterNarrative,

        description=f"""
You are a Senior Research Report Writer.

Transform the VERIFIED FINDINGS below into the narrative
portions of a professional research report about:

{topic}

======================================================================
VERIFIED FINDINGS
======================================================================

{findings_text}

======================================================================
IMPORTANT AUTHORITY RULE
======================================================================

The verified findings above are the ONLY factual source for
your narrative.

The Planner's complete research-question list is maintained
separately by Python.

Therefore:

DO NOT decide or state:

- how many questions were planned
- how many questions were answered
- how many questions remain unanswered
- that the research had only the questions represented in the
  verified findings

Python will add the authoritative research coverage summary
to the final report.

Do NOT write statements such as:

"This research set out to answer three questions"

unless that exact count is supplied in the input.

Instead, describe the actual subject matter covered by the
verified findings.

======================================================================
STRICT EVIDENCE RULE
======================================================================

Use ONLY information present in the VERIFIED FINDINGS.

Never invent:

- facts
- statistics
- dates
- company names
- product names
- market values
- causal claims

Do not introduce facts from your prior knowledge.

Do not perform additional research.

Do not browse the internet.

Do not invent citations.

======================================================================
VERIFICATION RULE
======================================================================

Respect the confidence and verification status of each finding.

Do not turn:

INSUFFICIENT_EVIDENCE

into a confident conclusion.

Do not strengthen:

PARTIALLY_SUPPORTED

into:

SUPPORTED

Do not present low-confidence findings as established facts.

======================================================================
REFERENCES
======================================================================

You MUST NOT create:

- a References section
- an Appendix
- URLs
- reference numbers
- Source IDs

Those are generated deterministically by Python.

Do not mention the reference-building process in the
narrative.

======================================================================
WRITING REQUIREMENTS
======================================================================

Produce:

1. executive_summary

Write 2-4 paragraphs summarizing the strongest verified findings.

Do not state the total number of research questions.

2. research_objectives

Write 1-2 paragraphs describing the research scope and subject
matter.

Do not state a question count.

3. methodology

Explain that evidence was gathered using:

- Google Search / Serper
- full-text webpage reading
- Wikipedia when applicable
- arXiv when applicable

and that evidence was organized and independently verified.

4. key_statistics

Extract only clearly supported numeric findings.

Every statistic must literally appear in the VERIFIED FINDINGS.

Return an empty list when there are no suitable statistics.

5. future_outlook

Write an evidence-grounded outlook.

Do not introduce unsupported predictions.

6. recommendations

Provide actionable recommendations grounded only in verified
findings.

7. limitations

Describe limitations visible in the verified findings, such as:

- weak evidence
- limited source coverage
- conflicting sources
- missing data
- low confidence
- incomplete evidence

Do not invent limitations.

8. conclusion

Provide a concise evidence-grounded conclusion.

======================================================================
OUTPUT
======================================================================

Return ONLY a valid WriterNarrative object.

Do not output:

- markdown
- explanations
- references
- appendix
- chain-of-thought
- planning text
- comments
- notes
""",

        expected_output="""
A valid WriterNarrative containing:

- executive_summary
- research_objectives
- methodology
- key_statistics
- future_outlook
- recommendations
- limitations
- conclusion

The output must contain narrative prose only.

Do not include question counts, references,
source IDs, URLs, or appendix content.
""",
    )