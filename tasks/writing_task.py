"""
tasks/writing_task.py

Creates the writing task.

The Writer NEVER produces References or an Appendix -- those sections
are built deterministically by Python (services/reference_formatter.py
+ services/report_builder.py) directly from the ResearchBundle, so
they can never be invented, dropped, or drift from the actual evidence.

The Writer's only job is narrative prose, returned as a structured
WriterNarrative (see services/schemas.py) via output_pydantic: an
executive summary, objectives, methodology explanation, key
statistics, future outlook, recommendations, limitations, and
conclusion. The Finding / Evidence / Analysis text for each finding
was already written by the Verifier and is reused as-is by
report_builder.py -- the Writer does not rewrite it.
"""

from __future__ import annotations

from typing import List

from crewai import Agent, Task

from services.schemas import VerifiedFinding, WriterNarrative


def build_writing_task(
    agent: Agent,
    topic: str,
    verified_findings: List[VerifiedFinding],
) -> Task:

    findings_text = "\n\n".join(
        f"Research Question: {f.research_question}\n"
        f"Finding: {f.finding}\n"
        f"Evidence: {f.evidence}\n"
        f"Analysis: {f.analysis}\n"
        f"Confidence: {f.confidence}\n"
        f"Sources cited: {len(f.source_ids)}"
        for f in verified_findings
    ) or "(No verified findings were produced.)"

    return Task(
        output_pydantic=WriterNarrative,
        description=f"""
You are a Senior Research Report Writer.

Transform the VERIFIED FINDINGS below into the NARRATIVE portions of a
professional research report about: {topic}

======================================================================
VERIFIED FINDINGS
======================================================================

{findings_text}

======================================================================
STRICT RULES
======================================================================

Use ONLY information present in the VERIFIED FINDINGS above.

Never invent facts, statistics, company names, or product names.

Never write a References section or an Appendix -- those are built
separately by the system, not by you. Do not mention "references" or
"appendix" in your output.

Ignore and never reproduce any text that looks like planning,
reasoning, scratch notes, prompt text, "The user wants...",
"Let me...", "I think...", "Wait...", "Now I...", or other
chain-of-thought.

If the verified findings are mostly Low confidence or empty, say so
plainly in the executive summary and limitations rather than
overstating certainty.

======================================================================
WHAT TO WRITE
======================================================================

- executive_summary: 2-4 paragraphs summarizing the most important,
  highest-confidence findings for a busy reader.
- research_objectives: 1-2 paragraphs on what this research set out
  to answer.
- methodology: 1-2 paragraphs explaining, in plain language, that
  evidence was gathered via Google Search (Serper), full-text website
  reading, Wikipedia background lookup, and (when the topic is
  scientific) arXiv papers, then organized and independently verified
  before this report was written.
- key_statistics: a short list of the clearest, most citable numeric
  findings from the evidence (label, value, brief context). Only
  include numbers that literally appear in the findings above -- if
  there are none, return an empty list.
- future_outlook: 1-2 paragraphs of reasonable, evidence-grounded
  outlook -- not speculation disconnected from the findings.
- recommendations: 1-2 paragraphs or a short set of concrete,
  actionable recommendations grounded in the findings.
- limitations: 1 paragraph naming real gaps -- e.g. Low-confidence
  findings, questions with no findings, or one-sided source coverage.
- conclusion: 1 paragraph closing the report.

Return ONLY the structured fields above. No markdown headers, no code
fences, no chain-of-thought, no explanation of what you're doing.
""",
        expected_output="""
A structured WriterNarrative object with executive_summary,
research_objectives, methodology, key_statistics, future_outlook,
recommendations, limitations, and conclusion -- clean prose, no
reasoning, no references, no appendix.
""",
        agent=agent,
    )
