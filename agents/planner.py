"""
agents/planner.py

Planner Agent: understands the topic and produces a research plan
(4-6 research questions). Pure reasoning -- this agent MUST NOT call
any external tools, so `tools=[]` is intentional and permanent.
"""

from __future__ import annotations

from crewai import Agent

from config import get_llm


def build_planner_agent() -> Agent:
    return Agent(
        role="Research Planner",
        goal=(
            "Break down a research topic into a clear, focused research plan "
            "with 4-6 specific research questions that guide what information "
            "needs to be found."
        ),
        backstory=(
            "You are a seasoned research strategist who has planned hundreds of "
            "analyst reports. You never gather information yourself -- you decide "
            "what questions need answers, and someone else finds the answers. "
            "You are precise, avoid vague questions, and keep questions "
            "non-overlapping."
        ),
        tools=[],
        llm=get_llm(),
        allow_delegation=False,
        verbose=False,
    )
