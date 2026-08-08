"""tasks/planning_task.py -- builds the Planner Agent's Task."""

from __future__ import annotations

from crewai import Agent, Task


def build_planning_task(agent: Agent, topic: str) -> Task:
    return Task(
        description=(
            f"Research topic: \"{topic}\"\n\n"
            "Produce a short research plan for this topic:\n"
            "1. A one-sentence framing of why this topic matters right now.\n"
            "2. Exactly 4 to 6 specific, non-overlapping research questions "
            "that, once answered, would fully cover the topic.\n\n"
            "Do not answer the questions yourself. Do not use any tools."
        ),
        expected_output=(
            "A short framing sentence followed by a numbered list of 4-6 "
            "research questions."
        ),
        agent=agent,
    )
