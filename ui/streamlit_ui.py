"""
ui/streamlit_ui.py

Modern Streamlit UI for the AI Research Agent.

Layout:
    - Research topic textbox
    - Research button
    - Progress bar + live activity panel (via StreamingService)
    - Final report viewer
    - Download PDF / DOCX buttons
    - Clear button
"""

from __future__ import annotations

import uuid

import streamlit as st

from crews.research_crew import ResearchCrew
from services.auth import require_login
from services.rate_limiter import check_and_record, runs_today
from services.streaming_service import StreamingService
from ui.theme import inject_custom_css

PAGE_TITLE = "AI Research Agent"


def _init_session_state() -> None:
    defaults = {
        "topic_input": "",
        "result": None,
        "is_running": False,
        "session_id": uuid.uuid4().hex,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _clear() -> None:
    st.session_state["topic_input"] = ""
    st.session_state["result"] = None
    st.session_state["is_running"] = False


def render() -> None:
    st.set_page_config(page_title=PAGE_TITLE, page_icon="🔬", layout="centered")
    inject_custom_css()

    if not require_login():
        return

    _init_session_state()

    st.title("🔬 AI Research Agent")
    st.caption(
        "Deterministic multi-agent research pipeline — powered by CrewAI. "
        "Enter a topic and get a verified, sourced report as PDF and DOCX."
    )

    topic = st.text_input(
        "Research Topic",
        key="topic_input",
        placeholder="e.g. Future of Quantum Computing",
    )

    col_run, col_clear = st.columns([3, 1])
    run_clicked = col_run.button("🚀 Research", type="primary", use_container_width=True)
    clear_clicked = col_clear.button("🧹 Clear", use_container_width=True)

    if clear_clicked:
        _clear()
        st.rerun()

    if run_clicked:
        if not topic.strip():
            st.warning("Please enter a research topic first.")
        else:
            limit = check_and_record(st.session_state["session_id"])
            if not limit.allowed:
                st.error(f"⏳ {limit.reason}")
            else:
                st.session_state["is_running"] = True
                _run_pipeline(topic.strip())

    st.caption(f"Research runs today: {runs_today()}")

    result = st.session_state.get("result")
    if result:
        st.divider()
        st.subheader(f"📄 Report: {result.topic}")

        with st.expander("🗂️ Research Plan", expanded=False):
            st.markdown(result.research_plan)

        st.markdown(result.markdown_report)

        st.divider()
        dl_col1, dl_col2, dl_col3 = st.columns(3)

        if result.pdf_path and result.pdf_path.exists():
            with dl_col1:
                st.download_button(
                    "⬇️ Download PDF",
                    data=result.pdf_path.read_bytes(),
                    file_name=result.pdf_path.name,
                    mime="application/pdf",
                    use_container_width=True,
                )
        else:
            dl_col1.info("PDF generation unavailable — see Markdown above.")

        if result.docx_path and result.docx_path.exists():
            with dl_col2:
                st.download_button(
                    "⬇️ Download DOCX",
                    data=result.docx_path.read_bytes(),
                    file_name=result.docx_path.name,
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    use_container_width=True,
                )
        else:
            dl_col2.info("DOCX generation unavailable.")

        if result.html_path and result.html_path.exists():
            with dl_col3:
                st.download_button(
                    "⬇️ Download Interactive HTML",
                    data=result.html_path.read_bytes(),
                    file_name=result.html_path.name,
                    mime="text/html",
                    use_container_width=True,
                )
        else:
            dl_col3.info("HTML generation unavailable.")


def _run_pipeline(topic: str) -> None:
    st.divider()
    st.subheader("📡 Live Activity")

    streaming = StreamingService()

    def on_progress(message: str, percent: int) -> None:
        streaming.update(message, percent)

    try:
        crew = ResearchCrew()
        result = crew.run(topic, on_progress=on_progress)
        streaming.complete()
        st.session_state["result"] = result
        st.session_state["is_running"] = False
        st.success("Research completed.")
    except Exception as exc:  # noqa: BLE001 - surface pipeline errors to the user
        st.session_state["is_running"] = False
        st.error(f"Something went wrong while researching this topic: {exc}")