"""
crews/research_crew.py

Orchestrates the full pipeline in a FIXED, deterministic order:

    Planner Agent
        -> Research Service (plain Python, external calls)
        -> Researcher Agent          (structured output: OrganizedFindingsOutput)
        -> Verifier Agent            (structured output: VerifiedFindingsOutput)
        -> Writer Agent              (structured output: WriterNarrative)
        -> report_builder.py         (plain Python: resolves Source IDs,
                                       builds References + Appendix, assembles
                                       ReportModel)
        -> report_validator.py       (plain Python: validates; re-runs the
                                       Writer stage on failure, up to a retry cap)
        -> Markdown + PDF + DOCX + HTML generation (plain Python)

Each agent runs inside its own single-task Crew rather than one big
auto-orchestrated Crew. This is intentional: it means CrewAI is never
in charge of deciding what happens next or which tool to call --
*this class* is. That is what makes the workflow deterministic and
easy to explain in an interview: every step is an explicit Python
function call, in a fixed order, every time.

Metadata (titles, domains, URLs) never passes through the LLM as free
text after the Research Service collects it: agents cite short Source
IDs, and report_builder.py resolves those IDs back to full metadata
deterministically. See services/reference_formatter.py.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from crewai import Crew, Process

from agents.planner import build_planner_agent
from agents.researcher import build_researcher_agent
from agents.verifier import build_verifier_agent
from agents.writer import build_writer_agent
from config import settings
from services.html_renderer import render_html
from services.logger import pipeline_logger
from services.report_builder import build_report_model, render_markdown
from services.report_formatter import parse_markdown_report
from services.report_validator import validate_report
from services.evidence_builder import build_evidence_package
from services.research_service import ResearchService
from services.schemas import (
    OrganizedFindingsOutput,
    ReportModel,
    VerifiedFindingsOutput,
    WriterNarrative,
)
from tasks.planning_task import build_planning_task
from tasks.research_task import build_research_organization_task
from tasks.verification_task import build_verification_task
from tasks.writing_task import build_writing_task
from tools.docx_generator import generate_docx
from tools.pdf_generator import generate_pdf
from services.single_source_builder import build_single_source_evidence
from services.merge_findings import merge_findings
ProgressCallback = Callable[[str, int], None]

MAX_WRITER_RETRIES = 2


@dataclass
class ResearchOutput:
    topic: str
    research_plan: str
    verified_findings: str
    markdown_report: str
    report: ReportModel
    pdf_path: Optional[Path]
    docx_path: Optional[Path]
    html_path: Optional[Path]


class ResearchCrew:
    """Deterministic pipeline controller. Not a single auto-run Crew."""

    def __init__(self) -> None:
        self.research_service = ResearchService()
        self._last_bundle = None

    def run(self, topic: str, on_progress: Optional[ProgressCallback] = None) -> ResearchOutput:
        def emit(message: str, percent: int) -> None:
            if on_progress:
                on_progress(message, percent)

        safe_slug = _slugify(topic)

        emit("🔵 Research Started", 2)

        # --- Stage 1: Planner Agent ---
        emit("📝 Planning Research", 8)
        research_plan = self._run_planning_stage(topic)

        # --- Stage 2: Research Service (deterministic, non-agent) ---
        bundle = self.research_service.run(
    topic,
    on_progress=on_progress,
        )

        self._last_bundle = bundle

# Build a compact evidence package instead of sending raw webpages
# to the Research Organization Agent.
        evidence_text = build_evidence_package(bundle)

        # --- Stage 3: Researcher Agent (structured, ID-based citations) ---
        emit("🧠 Organizing Research", 60)
        organized = []

        for page in bundle.pages:
            evidence = build_single_source_evidence(page)

            finding = self._run_research_organization_stage(
                research_plan,
                evidence,
            )

            organized.append(finding)

        organized = merge_findings(organized)

        # --- Stage 4: Verifier Agent (structured, ID-based citations) ---
        emit("✔ Verifying Information", 72)
        verified = self._run_verification_stage(organized)

        # --- Stage 5: Writer Agent (structured narrative only) ---
        emit("📝 Writing Report", 82)
        narrative = self._run_writing_stage(topic, verified.findings)

        # --- Stage 6: Build + validate the structured report (plain Python) ---
        emit("🧩 Assembling Report", 88)
        report, markdown_report = self._build_and_validate_report(
            topic, verified.findings, narrative
        )

        # --- Stage 7: Render Markdown/PDF/DOCX/HTML (plain Python) ---
        pdf_path = None
        docx_path = None
        html_path = None
        formatted = parse_markdown_report(markdown_report)

        emit("📄 Generating PDF", 92)
        try:
            with pipeline_logger.track("generate_pdf"):
                pdf_path = generate_pdf(formatted, settings.output_dir / f"{safe_slug}.pdf")
        except Exception:
            # Per spec: if PDF generation fails, still return Markdown.
            pdf_path = None

        emit("📄 Generating DOCX", 95)
        try:
            with pipeline_logger.track("generate_docx"):
                docx_path = generate_docx(formatted, settings.output_dir / f"{safe_slug}.docx")
        except Exception:
            docx_path = None

        emit("🌐 Generating HTML Report", 98)
        try:
            with pipeline_logger.track("generate_html"):
                html_path = render_html(report, settings.output_dir / f"{safe_slug}.html")
        except Exception:
            html_path = None

        emit("✅ Research Completed", 100)

        return ResearchOutput(
            topic=topic,
            research_plan=research_plan,
            verified_findings=_verified_findings_debug_text(verified),
            markdown_report=markdown_report,
            report=report,
            pdf_path=pdf_path,
            docx_path=docx_path,
            html_path=html_path,
        )

    # ------------------------------------------------------------------
    # Individual, single-task crew stages
    # ------------------------------------------------------------------

    def _run_planning_stage(self, topic: str) -> str:
        with pipeline_logger.track("planning_stage"):
            agent = build_planner_agent()
            task = build_planning_task(agent, topic)
            crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
            result = crew.kickoff()
            return str(result)

    def _run_research_organization_stage(
        self, research_plan: str, raw_material: str
    ) -> OrganizedFindingsOutput:
        with pipeline_logger.track("research_organization_stage"):
            agent = build_researcher_agent()
            task = build_research_organization_task(agent, research_plan, raw_material)
            crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
            result = crew.kickoff()
            if result.pydantic is not None:
                return result.pydantic
            return OrganizedFindingsOutput()

    def _run_verification_stage(
        self, organized: OrganizedFindingsOutput
    ) -> VerifiedFindingsOutput:
        with pipeline_logger.track("verification_stage"):
            agent = build_verifier_agent()
            task = build_verification_task(agent, organized)
            crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
            result = crew.kickoff()
            if result.pydantic is not None:
                return result.pydantic
            return VerifiedFindingsOutput()

    def _run_writing_stage(self, topic: str, verified_findings) -> WriterNarrative:
        with pipeline_logger.track("writing_stage"):
            agent = build_writer_agent()
            task = build_writing_task(agent, topic, verified_findings)
            crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
            result = crew.kickoff()
            if result.pydantic is not None:
                return result.pydantic
            return WriterNarrative()

    def _build_and_validate_report(self, topic, verified_findings, narrative):
        """
        Build the structured ReportModel + Markdown, validate it, and
        re-run ONLY the Writer stage (never the whole pipeline) if
        validation fails -- up to MAX_WRITER_RETRIES times.
        """
        bundle_findings = verified_findings

        attempt_narrative = narrative
        for attempt in range(MAX_WRITER_RETRIES + 1):
            report = build_report_model(
                topic, bundle_findings, attempt_narrative, self._last_bundle
            )
            markdown_report = render_markdown(report)
            result = validate_report(report, markdown_report)

            if result.ok or attempt == MAX_WRITER_RETRIES:
                if not result.ok:
                    print("=" * 80)
                    print("REPORT VALIDATION: proceeding after max retries with issues:")
                    for issue in result.issues:
                        print(f" - {issue}")
                    print("=" * 80)
                return report, markdown_report

            print("=" * 80)
            print(f"REPORT VALIDATION FAILED (attempt {attempt + 1}) -- regenerating narrative:")
            for issue in result.issues:
                print(f" - {issue}")
            print("=" * 80)
            attempt_narrative = self._run_writing_stage(topic, bundle_findings)

        # Unreachable, but keeps type-checkers happy.
        report = build_report_model(topic, bundle_findings, attempt_narrative, self._last_bundle)
        return report, render_markdown(report)


def _verified_findings_debug_text(verified: VerifiedFindingsOutput) -> str:
    return "\n\n".join(
        f"Q: {f.research_question}\nFinding: {f.finding}\nConfidence: {f.confidence}"
        for f in verified.findings
    ) or "(no verified findings)"


def _slugify(text: str) -> str:
    slug = "".join(c.lower() if c.isalnum() else "-" for c in text).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    timestamp = int(time.time())
    return f"{slug[:50] or 'report'}-{timestamp}"
