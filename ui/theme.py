"""
ui/theme.py

Custom CSS for the Streamlit app.

Two jobs:

1. Fix wide tables (e.g. the Appendix table in the report) so they
   scroll horizontally *inside their own box* instead of blowing out
   the whole page.
2. Give the app a less generic "default Streamlit" look — a
   terminal-style live activity feed, nicer buttons/cards, subtle
   motion on the active step.

Pure CSS/HTML. No behavior changes if this module is removed.
"""

from __future__ import annotations

import streamlit as st


def inject_custom_css() -> None:
    st.markdown(
        """
<style>

/* ============================================================
   1. TABLE OVERFLOW FIX
   ------------------------------------------------------------
   Any markdown table (e.g. the Appendix / References tables in
   the generated report) scrolls horizontally within its own
   rounded box instead of stretching the whole page.
   ============================================================ */

div[data-testid="stMarkdownContainer"] table {
    display: block;
    max-width: 100%;
    overflow-x: auto;
    white-space: nowrap;
    border-radius: 10px;
    border: 1px solid rgba(250, 250, 250, 0.12);
}

div[data-testid="stMarkdownContainer"] table thead th {
    position: sticky;
    top: 0;
    background: #1c2430;
}

div[data-testid="stMarkdownContainer"] table::-webkit-scrollbar {
    height: 8px;
}

div[data-testid="stMarkdownContainer"] table::-webkit-scrollbar-thumb {
    background: rgba(120, 150, 255, 0.35);
    border-radius: 999px;
}

/* ============================================================
   2. LIVE ACTIVITY FEED (terminal-style trace)
   ============================================================ */

.activity-feed {
    font-family: "SFMono-Regular", Consolas, "Liberation Mono",
        Menlo, monospace;
    font-size: 13px;
    background: #0d1117;
    border: 1px solid rgba(250, 250, 250, 0.10);
    border-radius: 10px;
    padding: 10px 4px;
}

.log-row {
    display: flex;
    align-items: baseline;
    gap: 10px;
    padding: 5px 12px;
    border-radius: 6px;
    animation: log-fade-in 0.25s ease-out;
}

@keyframes log-fade-in {
    from { opacity: 0; transform: translateY(-2px); }
    to   { opacity: 1; transform: translateY(0); }
}

.log-icon {
    flex: 0 0 20px;
}

.log-text {
    flex: 1;
    min-width: 0;
    overflow-wrap: anywhere;
    color: #c9d1d9;
}

.log-time {
    flex: 0 0 auto;
    color: #6e7681;
    font-size: 11px;
}

.log-row-active {
    background: rgba(88, 166, 255, 0.10);
}

.log-row-active .log-text {
    color: #58a6ff;
    font-weight: 600;
}

.log-row-active .log-icon {
    animation: log-pulse 1.1s ease-in-out infinite;
}

@keyframes log-pulse {
    0%, 100% { opacity: 1; }
    50%      { opacity: 0.35; }
}

.log-row-done .log-text {
    color: #8b949e;
}

/* ============================================================
   3. GENERAL POLISH
   ============================================================ */

div[data-testid="stStatusWidget"] { display: none; }

.stButton > button {
    border-radius: 8px;
    transition: transform 0.05s ease-in-out;
}

.stButton > button:active {
    transform: scale(0.98);
}

</style>
""",
        unsafe_allow_html=True,
    )