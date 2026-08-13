"""
services/streaming_service.py

Drives the "Live Activity Panel" and progress bar in the Streamlit UI.

This is the ONLY place that decides what the user sees. It never
prints raw CrewAI/agent logs -- callers pass short, user-friendly
messages (see crews/research_crew.py for the canonical stage list),
and this service is responsible for rendering them live.

Renders as a scrollable, terminal-style trace (most recent step
highlighted and pulsing, earlier steps dimmed with an elapsed-time
stamp) rather than a flat growing bullet list -- so a long research
run reads like watching an agent work, not like a static log dump.

Deliberately decoupled: `ResearchCrew` takes any callable matching the
`on_progress(message: str, percent: int) -> None` signature, so this
class is the Streamlit-specific implementation of that callback.
"""

from __future__ import annotations

import html
import time
from dataclasses import dataclass, field
from typing import List, TypedDict

import streamlit as st


class _LogEntry(TypedDict):
    icon: str
    text: str
    elapsed: float


def _split_icon(message: str) -> tuple[str, str]:
    """
    Pipeline messages are already authored as "<emoji> <text>"
    (see crews/research_crew.py and services/research_service.py).
    Split the emoji out so it can be styled separately.
    """

    parts = message.split(" ", 1)

    if len(parts) == 2 and not parts[0].isascii():
        return parts[0], parts[1]

    return "•", message


@dataclass
class StreamingService:
    """Renders a live, terminal-style activity trace during a run."""

    history: List[_LogEntry] = field(default_factory=list)
    max_visible_rows: int = 12

    def __post_init__(self) -> None:
        self._start_time = time.time()
        self.progress_bar = st.progress(0)
        self.status_placeholder = st.empty()
        # Fixed-height, independently-scrolling container so a long
        # run doesn't push the whole page down.
        self.log_container = st.container(height=280, border=False)
        self.log_placeholder = self.log_container.empty()

    def update(self, message: str, percent: int) -> None:
        icon, text = _split_icon(message)

        self.history.append(
            {
                "icon": icon,
                "text": text,
                "elapsed": time.time() - self._start_time,
            }
        )

        self.progress_bar.progress(min(max(percent, 0), 100))
        self.status_placeholder.markdown(f"**{message}**")
        self._render()

    def complete(self) -> None:
        self.progress_bar.progress(100)
        self._render(force_all_done=True)

    # ----------------------------------------------------------
    # RENDERING
    # ----------------------------------------------------------

    def _render(self, force_all_done: bool = False) -> None:
        rows_html = []
        last_index = len(self.history) - 1

        for index, entry in enumerate(self.history):
            is_active = (index == last_index) and not force_all_done
            row_class = "log-row-active" if is_active else "log-row-done"

            rows_html.append(
                f'<div class="log-row {row_class}">'
                f'<span class="log-icon">{entry["icon"]}</span>'
                f'<span class="log-text">{html.escape(entry["text"])}</span>'
                f'<span class="log-time">{entry["elapsed"]:.1f}s</span>'
                f"</div>"
            )

        body = "".join(rows_html) or (
            '<div class="log-row"><span class="log-text">'
            "Waiting to start…</span></div>"
        )

        self.log_placeholder.markdown(
            f'<div class="activity-feed">{body}</div>',
            unsafe_allow_html=True,
        )