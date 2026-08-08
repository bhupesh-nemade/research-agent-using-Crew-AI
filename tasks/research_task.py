"""
tasks/research_task.py

Creates the Research Organization task.

The Researcher Agent receives deterministic evidence collected by the
Research Service (one webpage at a time) and organizes it into
structured findings.

This agent NEVER performs research.

It NEVER searches the web.

It ONLY organizes evidence from ONE source.

The output is parsed directly into OrganizedFindingsOutput via
CrewAI's output_pydantic.
"""

from __future__ import annotations

from crewai import Agent, Task

from services.schemas import OrganizedFindingsOutput


def build_research_organization_task(
    agent: Agent,
    research_plan: str,
    research_material: str,
) -> Task:

    return Task(
        agent=agent,
        output_pydantic=OrganizedFindingsOutput,
        description=f"""
You are the Research Organization Agent.

Research has ALREADY been completed.

Your ONLY responsibility is to organize evidence collected from ONE
webpage into structured findings.

You MUST NOT perform any research.

You MUST NOT search the web.

You MUST NOT invent facts.

You MUST NOT invent citations.

You MUST NOT invent URLs.

======================================================================
RESEARCH PLAN
======================================================================

{research_plan}

======================================================================
SOURCE EVIDENCE
======================================================================

{research_material}

======================================================================
INSTRUCTIONS
======================================================================

This evidence comes from ONE SOURCE ONLY.

Read ONLY this evidence.

This source may answer:

- none
- one
- several

research questions.

Only create findings that are directly supported by this source.

Do NOT create findings for questions that are not answered by this source.

Extract:

• important facts

• important statistics

• important dates

• company names

• product names

• technical claims

Preserve them exactly.

Do NOT compare with other sources.

Do NOT merge findings across websites.

Do NOT infer agreement or disagreement.

Do NOT add outside knowledge.

======================================================================
SOURCE ID RULE
======================================================================

Every evidence block contains Source IDs such as:

S1

P2

W1

A3

Every finding MUST contain at least one Source ID.

Use ONLY Source IDs that literally appear in the evidence.

Never write:

• titles

• domains

• URLs

inside source_ids.

Example:

Correct

source_ids:
["P2"]

Wrong

source_ids:
["https://ibm.com"]

If no Source ID supports a finding,

DO NOT create that finding.

======================================================================
OUTPUT LIMITS
======================================================================

Return AT MOST 5 findings.

The ENTIRE response must be under 700 words.

Keep every summary under 2 sentences.

Keep every evidence section under 2 sentences.

Do NOT repeat evidence.

Do NOT repeat statistics.

Do NOT repeat company names unless required.

Prefer concise findings over exhaustive findings.

======================================================================
OUTPUT FORMAT
======================================================================

Return findings.

Each finding contains exactly:

research_question

summary

evidence

source_ids

======================================================================
IMPORTANT
======================================================================

Return ONLY a valid OrganizedFindingsOutput object.

Do NOT output markdown.

Do NOT output explanations.

Do NOT output notes.

Do NOT output comments.

Do NOT output introductions.

Do NOT output conclusions.

Do NOT output reasoning.

Do NOT output planning text.

Do NOT output chain-of-thought.

The response must be directly parseable into the
OrganizedFindingsOutput schema.
""",
        expected_output="""
Return ONLY a valid OrganizedFindingsOutput object.

Each finding contains:

- research_question
- summary
- evidence
- source_ids

Return no more than 5 findings.

The response must be valid for direct parsing into
OrganizedFindingsOutput.
""",
    )