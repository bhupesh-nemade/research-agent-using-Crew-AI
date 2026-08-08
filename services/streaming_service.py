"""
services/streaming_service.py

Drives the "Live Activity Panel" and progress bar in the Streamlit UI.

This is the ONLY place that decides what the user sees. It never
prints raw CrewAI/agent logs -- callers pass short, user-friendly
messages (see crews/research_crew.py for the canonical stage list),
and this service is responsible for rendering them live.

Deliberately decoupled: `ResearchCrew` takes any callable matching the
`on_progress(message: str, percent: int) -> None` signature, so this
class is the Streamlit-specific implementation of that callback.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

import streamlit as st


@dataclass
class StreamingService:
    """Wraps Streamlit placeholders for live progress updates."""

    history: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.progress_bar = st.progress(0)
        self.status_placeholder = st.empty()
        self.log_placeholder = st.empty()

    def update(self, message: str, percent: int) -> None:
        """Push a new friendly status message and update the progress bar."""
        self.history.append(message)
        self.progress_bar.progress(min(max(percent, 0), 100))
        self.status_placeholder.markdown(f"**{message}**")
        self.log_placeholder.markdown(
            "\n".join(f"- {entry}" for entry in self.history)
        )

    def complete(self) -> None:
        self.progress_bar.progress(100)
