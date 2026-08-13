"""
tasks/planning_task.py

Planner task.

The Planner decides WHAT needs to be researched.
It does not answer the questions.
"""

from __future__ import annotations

from crewai import Agent, Task

from services.schemas import ResearchPlanOutput


def build_planning_task(
    agent: Agent,
    topic: str,
) -> Task:

    return Task(
        agent=agent,

        output_pydantic=ResearchPlanOutput,

        description=f"""
You are the Research Planning Agent.

The user wants a research report about:

"{topic}"

Your responsibility is ONLY to create the research plan.

You must determine what questions need to be answered
to produce a comprehensive and evidence-based report.

You are NOT responsible for answering the questions.

You are NOT responsible for searching the web.

You are NOT responsible for collecting sources.

======================================================================
RESEARCH PLAN
======================================================================

Create:

1. A concise framing of what the research should investigate.

2. Exactly 4 to 6 research questions.

Every research question must:

- directly relate to the topic
- cover a meaningful dimension of the topic
- be specific and answerable using external evidence
- be suitable for web search
- avoid unnecessary overlap with other questions
- avoid vague wording
- avoid yes/no questions

Bad:

"Is AI important?"

Good:

"How is AI adoption affecting major industries?"

Bad:

"What is AI?"

Good:

"What major technological developments are currently shaping AI?"

======================================================================
QUESTION DESIGN
======================================================================

The questions should collectively cover the important dimensions
of the topic.

Depending on the topic, consider dimensions such as:

- current state
- technological developments
- economic impact
- business impact
- adoption
- risks
- challenges
- regulation
- research
- future outlook

Do not force irrelevant dimensions into the plan.

======================================================================
IMPORTANT
======================================================================

The research system will later search for EACH question separately.

Therefore, make every question useful as a research/search target.

Do NOT answer any question.

Do NOT provide sources.

Do NOT provide URLs.

Return ONLY a valid ResearchPlanOutput object.
""",

        expected_output="""
A valid ResearchPlanOutput containing:

- framing
- 4 to 6 research questions

No additional text outside the structured output.
""",
    )