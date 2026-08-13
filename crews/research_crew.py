"""
crews/research_crew.py

Main deterministic research pipeline.

Pipeline:

    Planner
        ↓
    Question-driven source collection
        ↓
    Deterministic source identity assignment
        ↓
    Research organization
        ↓
    Verification
        ↓
    Writing
        ↓
    Report generation

CrewAI is used for agent reasoning.

Python controls the deterministic workflow.

Important source-ID rule:

Python assigns Source IDs.

LLMs are never allowed to create Source IDs.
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

from services.report_builder import (
    build_report_model,
    render_markdown,
)

from services.report_formatter import (
    parse_markdown_report,
)

from services.report_validator import (
    validate_report,
)

from services.research_service import (
    ResearchService,
)

from services.schemas import (
    OrganizedFindingsOutput,
    ReportModel,
    ResearchPlanOutput,
    SourceReference,
    VerifiedFindingsOutput,
    WriterNarrative,
)

from services.single_source_builder import (
    build_single_source_evidence,
)

from services.merge_findings import (
    merge_findings,
)

from tasks.planning_task import (
    build_planning_task,
)

from tasks.research_task import (
    build_research_organization_task,
)

from tasks.verification_task import (
    build_verification_task,
)

from tasks.writing_task import (
    build_writing_task,
)

from tools.docx_generator import (
    generate_docx,
)

from tools.pdf_generator import (
    generate_pdf,
)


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

    def __init__(self) -> None:

        self.research_service = ResearchService()

        self._last_bundle = None

        # One ID for the complete research execution.
        self._run_id: str | None = None

        # Python-controlled evidence registry.
        #
        # Source ID -> evidence package
        self._source_evidence_by_id: dict[
            str,
            str,
        ] = {}

    # ==========================================================
    # MAIN PIPELINE
    # ==========================================================

    def run(
        self,
        topic: str,
        on_progress: Optional[
            ProgressCallback
        ] = None,
    ) -> ResearchOutput:

        # ======================================================
        # CREATE RUN ID
        # ======================================================

        self._run_id = (
            pipeline_logger.create_run_id()
        )

        run_started = time.perf_counter()

        print("=" * 100)
        print(
            f"RESEARCH RUN ID: {self._run_id}"
        )
        print("=" * 100)

        def emit(
            message: str,
            percent: int,
        ) -> None:

            if on_progress:

                on_progress(
                    message,
                    percent,
                )

        safe_slug = _slugify(
            topic
        )

        emit(
            "🔵 Research Started",
            2,
        )

        # ======================================================
        # 1. PLANNER
        # ======================================================

        emit(
            "📝 Planning Research",
            8,
        )

        research_plan = (
            self._run_planning_stage(
                topic
            )
        )

        research_plan_text = (
            _format_research_plan(
                research_plan
            )
        )

        print("=" * 100)
        print("RESEARCH PLAN")
        print("=" * 100)

        print(
            research_plan_text
        )

        print("=" * 100)

        # ======================================================
        # 2. QUESTION-DRIVEN RESEARCH
        # ======================================================

        emit(
            "🔍 Researching planned questions",
            15,
        )

        bundle = (
            self.research_service.run(
                topic=topic,
                research_questions=(
                    research_plan.questions
                ),
                on_progress=on_progress,
                run_id=self._run_id,
            )
        )

        self._last_bundle = bundle

        # ======================================================
        # 3. SOURCE COLLECTION VALIDATION
        # ======================================================

        emit(
            (
                f"📚 Collected "
                f"{bundle.successful_page_count}/"
                f"{bundle.requested_source_count} "
                f"usable sources | "
                f"{bundle.covered_question_count}/"
                f"{len(bundle.research_questions)} "
                f"questions covered"
            ),
            55,
        )

        if bundle.successful_page_count == 0:

            raise RuntimeError(
                "Research failed: no usable sources were collected."
            )

        # ======================================================
        # 4. ASSIGN CANONICAL SOURCE IDs
        # ======================================================

        self._assign_source_ids(
            bundle
        )

        print("=" * 100)
        print("SOURCE REGISTRY")
        print("=" * 100)

        for source in bundle.source_registry:

            print(
                f"{source.source_id} | "
                f"{source.domain} | "
                f"{source.url}"
            )

        print("=" * 100)

        # ======================================================
        # 5. RESEARCH ORGANIZATION
        # ======================================================

        emit(
            "🧠 Organizing Research Answers",
            60,
        )

        organized_outputs = []

        evidence_by_question: dict[
            str,
            list[str],
        ] = {}

        self._source_evidence_by_id = {}

        for page in bundle.pages:

            if not page.success:
                continue

            source_id = page.source_id

            if not source_id:
                continue

            evidence = (
                build_single_source_evidence(
                    page=page,
                    source_id=source_id,
                )
            )

            if not evidence:
                continue

            self._source_evidence_by_id[
                source_id
            ] = evidence

            question = (
                page.research_question.strip()
            )

            if not question:
                continue

            evidence_by_question.setdefault(
                question,
                [],
            ).append(
                evidence
            )

        # ======================================================
        # RUN ONE RESEARCHER CALL PER QUESTION
        # ======================================================

        total_questions = len(
            research_plan.questions
        )

        for position, question in enumerate(
            research_plan.questions,
            start=1,
        ):

            source_evidence = (
                evidence_by_question.get(
                    question,
                    [],
                )
            )

            emit(
                (
                    f"🧠 Researching question "
                    f"{position}/{total_questions}: "
                    f"{question}"
                ),
                min(
                    72,
                    60 + position * 3,
                ),
            )

            if not source_evidence:

                print(
                    (
                        f"⚠ No usable evidence "
                        f"for question: {question}"
                    )
                )

                continue

            combined_evidence = (
                "\n\n".join(
                    source_evidence
                )
            )

            finding = (
                self._run_research_organization_stage(
                    assigned_question=question,
                    raw_material=combined_evidence,
                )
            )

            finding = (
                self._sanitize_organized_findings(
                    finding
                )
            )

            organized_outputs.append(
                finding
            )

        organized = merge_findings(
            organized_outputs
        )

        # ======================================================
        # RESEARCHER DEBUG OUTPUT
        # ======================================================

        print(
            "\n========== RESEARCHER OUTPUT =========="
        )

        print(
            f"Researcher findings: "
            f"{len(organized.findings)}"
        )

        for i, finding in enumerate(
            organized.findings,
            start=1,
        ):

            print(
                f"\nFinding {i}"
            )

            print(
                f"Question: "
                f"{finding.research_question}"
            )

            print(
                f"Summary: "
                f"{finding.summary}"
            )

            print(
                f"Evidence: "
                f"{finding.evidence}"
            )

            print(
                f"Source IDs: "
                f"{finding.source_ids}"
            )

        print(
            "========================================\n"
        )

        # ======================================================
        # 6. VERIFICATION
        # ======================================================

        emit(
            "✔ Verifying Information",
            76,
        )

        verified = (
            self._run_verification_stage(
                organized
            )
        )

        # ======================================================
        # 7. WRITING
        # ======================================================

        emit(
            "📝 Writing Report",
            82,
        )

        narrative = (
            self._run_writing_stage(
                topic,
                verified.findings,
            )
        )

        # ======================================================
        # 8. REPORT BUILDING
        # ======================================================

        emit(
            "🧩 Assembling Report",
            88,
        )

        (
            report,
            markdown_report,
        ) = self._build_and_validate_report(
            topic,
            verified.findings,
            narrative,
        )

        # ======================================================
        # 9. RENDERING
        # ======================================================

        pdf_path: Optional[Path] = None
        docx_path: Optional[Path] = None
        html_path: Optional[Path] = None

        artifact_warnings: list[str] = []

        formatted = (
            parse_markdown_report(
                markdown_report
            )
        )

        # ------------------------------------------------------
        # PDF
        # ------------------------------------------------------

        emit(
            "📄 Generating PDF",
            92,
        )

        try:

            with pipeline_logger.track(
                "generate_pdf",
                run_id=self._run_id,
                metadata={
                    "topic": topic,
                    "report_status": report.status,
                },
            ):

                pdf_path = generate_pdf(
                    formatted,
                    _safe_output_path(
                        f"{safe_slug}.pdf",
                        run_id=self._run_id,
                    ),
                )

        except Exception as exc:

            warning = (
                f"PDF generation failed: {exc}"
            )

            artifact_warnings.append(
                warning
            )

            print(
                warning
            )

        # ------------------------------------------------------
        # DOCX
        # ------------------------------------------------------

        emit(
            "📄 Generating DOCX",
            95,
        )

        try:

            with pipeline_logger.track(
                "generate_docx",
                run_id=self._run_id,
                metadata={
                    "topic": topic,
                    "report_status": report.status,
                },
            ):

                docx_path = generate_docx(
                    formatted,
                    _safe_output_path(
                        f"{safe_slug}.docx",
                        run_id=self._run_id,
                    ),
                )

        except Exception as exc:

            warning = (
                f"DOCX generation failed: {exc}"
            )

            artifact_warnings.append(
                warning
            )

            print(
                warning
            )

        # ------------------------------------------------------
        # HTML
        # ------------------------------------------------------

        emit(
            "🌐 Generating HTML Report",
            98,
        )

        try:

            with pipeline_logger.track(
                "generate_html",
                run_id=self._run_id,
                metadata={
                    "topic": topic,
                    "report_status": report.status,
                },
            ):

                html_path = render_html(
                    report,
                    _safe_output_path(
                        f"{safe_slug}.html",
                        run_id=self._run_id,
                    ),
                )

        except Exception as exc:

            warning = (
                f"HTML generation failed: {exc}"
            )

            artifact_warnings.append(
                warning
            )

            print(
                warning
            )

        # ======================================================
        # FINAL REPORT STATUS
        # ======================================================
        #
        # Research status and document-generation status are
        # separate concerns.
        #
        # If research itself succeeded but one or more output
        # formats failed, the overall report becomes
        # COMPLETED_WITH_WARNINGS rather than FAILED.
        # ======================================================

        if (
            artifact_warnings
            and
            report.status != "FAILED"
        ):

            report.status = (
                "COMPLETED_WITH_WARNINGS"
            )

            report.limitations = (
                (
                    report.limitations.rstrip()
                    + "\n\n"
                    "Output generation warnings:\n"
                    +
                    "\n".join(
                        f"- {warning}"
                        for warning
                        in artifact_warnings
                    )
                )
            )

            # Re-render Markdown after changing the report status.
            markdown_report = (
                render_markdown(
                    report
                )
            )

        # ======================================================
        # FINAL RUN EVENT
        # ======================================================

        total_execution_time = (
            time.perf_counter()
            - run_started
        )

        if report.status == "FAILED":

            final_log_status = "error"

        elif report.status == "COMPLETED_WITH_WARNINGS":

            final_log_status = "warning"

        else:

            final_log_status = "success"

        pipeline_logger.write(
            stage="research_run_completed",
            execution_time=total_execution_time,
            status=final_log_status,
            run_id=self._run_id,
            metadata={
                "topic": topic,

                # Model used for this research run.
                # This is safe to log because it is not a secret.
                "model": settings.openrouter_model,

                "report_status": report.status,

                "planned_questions": (
                    report.planned_question_count
                ),

                "answered_questions": (
                    report.answered_question_count
                ),

                "unanswered_questions": (
                    len(
                        report.unanswered_questions
                    )
                ),

                "usable_sources": (
                    bundle.successful_page_count
                ),

                "source_attempts": (
                    bundle.source_attempts
                ),

                "search_rounds": (
                    bundle.search_rounds
                ),

                "verified_findings": (
                    len(
                        verified.findings
                    )
                ),

                "artifact_warnings": (
                    len(
                        artifact_warnings
                    )
                ),
            },
        )
                # ======================================================
                # FINAL UI MESSAGE
                # ======================================================

        if report.status == "COMPLETED":

            emit(
                "✅ Research Completed",
                100,
            )

        elif (
            report.status
            == "COMPLETED_WITH_WARNINGS"
        ):

            emit(
                "⚠ Research Completed With Warnings",
                100,
            )

        else:

            emit(
                "❌ Research Failed",
                100,
            )

        return ResearchOutput(
            topic=topic,
            research_plan=research_plan_text,
            verified_findings=(
                _verified_findings_debug_text(
                    verified
                )
            ),
            markdown_report=markdown_report,
            report=report,
            pdf_path=pdf_path,
            docx_path=docx_path,
            html_path=html_path,
        )

    # ==========================================================
    # SOURCE ID ASSIGNMENT
    # ==========================================================

    def _assign_source_ids(
        self,
        bundle,
    ) -> None:
        """
        Assign canonical Source IDs to successful pages.

        Failed pages NEVER receive a Source ID.
        """

        bundle.source_registry = []

        source_counter = 0

        for page in bundle.pages:

            if not page.success:

                page.source_id = None

                continue

            source_counter += 1

            source_id = (
                f"P{source_counter}"
            )

            page.source_id = source_id

            source_reference = (
                SourceReference(
                    source_id=source_id,
                    title=page.title,
                    url=page.url,
                    domain=page.domain,
                    source_type="web",
                    retrieved_at=page.retrieved_at,
                    characters=page.characters,
                    ref_number=source_counter,
                )
            )

            bundle.source_registry.append(
                source_reference
            )

        if (
            len(bundle.source_registry)
            != bundle.successful_page_count
        ):

            raise RuntimeError(
                (
                    "Source registry mismatch: "
                    f"registry="
                    f"{len(bundle.source_registry)}, "
                    f"successful_pages="
                    f"{bundle.successful_page_count}"
                )
            )

    # ==========================================================
    # SOURCE ID SANITIZATION
    # ==========================================================

    def _sanitize_organized_findings(
        self,
        organized: OrganizedFindingsOutput,
    ) -> OrganizedFindingsOutput:
        """
        Remove Source IDs that were not assigned by Python.
        """

        valid_source_ids = set(
            self._source_evidence_by_id.keys()
        )

        sanitized_findings = []

        for finding in organized.findings:

            valid_ids = []

            for source_id in finding.source_ids:

                normalized = (
                    str(source_id)
                    .strip()
                    .upper()
                )

                if (
                    normalized
                    in valid_source_ids
                    and normalized
                    not in valid_ids
                ):

                    valid_ids.append(
                        normalized
                    )

            if not valid_ids:

                print(
                    (
                        "⚠ Researcher finding rejected "
                        "because it contains no valid "
                        "Python-assigned Source IDs."
                    )
                )

                continue

            finding.source_ids = (
                valid_ids
            )

            sanitized_findings.append(
                finding
            )

        return OrganizedFindingsOutput(
            findings=sanitized_findings
        )

    # ==========================================================
    # PLANNER
    # ==========================================================

    def _run_planning_stage(
        self,
        topic: str,
    ) -> ResearchPlanOutput:

        with pipeline_logger.track(
            "planning_stage",
            run_id=self._run_id,
            metadata={
                "topic": topic,
            },
        ):

            agent = (
                build_planner_agent()
            )

            task = (
                build_planning_task(
                    agent,
                    topic,
                )
            )

            crew = Crew(
                agents=[agent],
                tasks=[task],
                process=Process.sequential,
                verbose=False,
            )

            result = crew.kickoff()

            if result.pydantic is not None:

                plan = result.pydantic

                questions = []

                seen = set()

                for question in plan.questions:

                    cleaned = " ".join(
                        question.split()
                    ).strip()

                    key = (
                        cleaned.lower()
                    )

                    if (
                        cleaned
                        and key not in seen
                    ):

                        seen.add(
                            key
                        )

                        questions.append(
                            cleaned
                        )

                if not 4 <= len(questions) <= 6:

                    raise RuntimeError(
                        (
                            "Planner produced "
                            f"{len(questions)} questions. "
                            "Expected 4 to 6."
                        )
                    )

                plan.questions = (
                    questions
                )

                return plan

            raise RuntimeError(
                "Planner failed to produce a valid ResearchPlanOutput."
            )

    # ==========================================================
    # RESEARCH ORGANIZATION
    # ==========================================================

    def _run_research_organization_stage(
        self,
        assigned_question: str,
        raw_material: str,
    ) -> OrganizedFindingsOutput:

        with pipeline_logger.track(
            "research_organization_stage",
            run_id=self._run_id,
            metadata={
                "research_question": assigned_question,
            },
        ):

            max_attempts = max(
                1,
                settings.llm_max_retries,
            )

            last_error: Exception | None = None

            for attempt in range(
                1,
                max_attempts + 1,
            ):

                print(
                    "\n"
                    "========== RESEARCHER ATTEMPT "
                    f"{attempt}/{max_attempts} =========="
                )

                try:

                    agent = (
                        build_researcher_agent()
                    )

                    task = (
                        build_research_organization_task(
                            agent=agent,
                            assigned_question=(
                                assigned_question
                            ),
                            research_material=(
                                raw_material
                            ),
                        )
                    )

                    crew = Crew(
                        agents=[agent],
                        tasks=[task],
                        process=Process.sequential,
                        verbose=False,
                    )

                    result = crew.kickoff()

                    if result.pydantic is None:

                        raise RuntimeError(
                            (
                                "Researcher returned no "
                                "structured output."
                            )
                        )

                    if not isinstance(
                        result.pydantic,
                        OrganizedFindingsOutput,
                    ):

                        raise TypeError(
                            (
                                "Researcher returned unexpected "
                                "output type: "
                                f"{type(result.pydantic).__name__}"
                            )
                        )

                    print(
                        (
                            "✓ Researcher succeeded for "
                            f"question on attempt "
                            f"{attempt}"
                        )
                    )

                    return result.pydantic

                except Exception as exc:

                    last_error = exc

                    print(
                        "\n"
                        "========== RESEARCHER ERROR =========="
                    )

                    print(
                        f"Question: "
                        f"{assigned_question}"
                    )

                    print(
                        f"Attempt: "
                        f"{attempt}/{max_attempts}"
                    )

                    print(
                        f"Error type: "
                        f"{type(exc).__name__}"
                    )

                    print(
                        f"Error: {exc}"
                    )

                    print(
                        "=======================================\n"
                    )

                    if attempt < max_attempts:

                        delay = (
                            settings.llm_retry_delay_seconds
                            * (2 ** (attempt - 1))
                        )

                        print(
                            (
                                f"Retrying Researcher in "
                                f"{delay:.1f} seconds..."
                            )
                        )

                        time.sleep(
                            delay
                        )

            print(
                (
                    "❌ Researcher failed after "
                    f"{max_attempts} attempts."
                )
            )

            if last_error:

                print(
                    f"Final Researcher error: "
                    f"{last_error}"
                )

            return OrganizedFindingsOutput(
                findings=[]
            )

    # ==========================================================
    # VERIFICATION
    # ==========================================================

    def _run_verification_stage(
        self,
        organized: OrganizedFindingsOutput,
    ) -> VerifiedFindingsOutput:

        with pipeline_logger.track(
            "verification_stage",
            run_id=self._run_id,
            metadata={
                "organized_findings": len(
                    organized.findings
                ),
            },
        ):

            if not organized.findings:

                print(
                    "⚠ No organized findings available for verification."
                )

                return VerifiedFindingsOutput(
                    findings=[]
                )

            max_attempts = max(
                1,
                settings.llm_max_retries,
            )

            last_error: Exception | None = None

            for attempt in range(
                1,
                max_attempts + 1,
            ):

                print(
                    "\n"
                    "========== VERIFICATION ATTEMPT "
                    f"{attempt}/{max_attempts} =========="
                )

                try:

                    agent = (
                        build_verifier_agent()
                    )

                    task = (
                        build_verification_task(
                            agent=agent,
                            organized_findings=organized,
                            source_evidence_by_id=(
                                self._source_evidence_by_id
                            ),
                        )
                    )

                    crew = Crew(
                        agents=[agent],
                        tasks=[task],
                        process=Process.sequential,
                        verbose=False,
                    )

                    result = crew.kickoff()

                    if result.pydantic is None:

                        raise RuntimeError(
                            "Verifier returned no structured output."
                        )

                    verified = (
                        result.pydantic
                    )

                    if not isinstance(
                        verified,
                        VerifiedFindingsOutput,
                    ):

                        raise TypeError(
                            (
                                "Verifier returned unexpected "
                                "output type: "
                                f"{type(verified).__name__}"
                            )
                        )

                    valid_source_ids = set(
                        self._source_evidence_by_id.keys()
                    )

                    sanitized_findings = []

                    allowed_statuses = {
                        "SUPPORTED",
                        "PARTIALLY_SUPPORTED",
                        "CONTRADICTED",
                        "INSUFFICIENT_EVIDENCE",
                    }

                    allowed_confidence = {
                        "High",
                        "Medium",
                        "Low",
                    }

                    for finding in (
                        verified.findings
                    ):

                        valid_ids = []

                        for source_id in (
                            finding.source_ids
                        ):

                            normalized = (
                                str(source_id)
                                .strip()
                                .upper()
                            )

                            if (
                                normalized
                                in valid_source_ids
                                and normalized
                                not in valid_ids
                            ):

                                valid_ids.append(
                                    normalized
                                )

                        if not valid_ids:

                            print(
                                (
                                    "⚠ Dropping verified finding "
                                    "because it contains no valid "
                                    "Python-assigned Source IDs."
                                )
                            )

                            continue

                        if (
                            finding.verification_status
                            not in allowed_statuses
                        ):

                            print(
                                (
                                    "⚠ Dropping finding with "
                                    "invalid verification status: "
                                    f"{finding.verification_status}"
                                )
                            )

                            continue

                        if (
                            finding.confidence
                            not in allowed_confidence
                        ):

                            finding.confidence = "Low"

                        finding.source_ids = (
                            valid_ids
                        )

                        sanitized_findings.append(
                            finding
                        )

                    verified_result = (
                        VerifiedFindingsOutput(
                            findings=sanitized_findings
                        )
                    )

                    print(
                        (
                            "✓ Verification succeeded: "
                            f"{len(verified_result.findings)} "
                            "verified findings"
                        )
                    )

                    return verified_result

                except Exception as exc:

                    last_error = exc

                    print(
                        "\n"
                        "========== VERIFIER ERROR =========="
                    )

                    print(
                        f"Attempt: "
                        f"{attempt}/{max_attempts}"
                    )

                    print(
                        f"Error type: "
                        f"{type(exc).__name__}"
                    )

                    print(
                        f"Error: "
                        f"{exc}"
                    )

                    print(
                        "====================================\n"
                    )

                    if attempt < max_attempts:

                        delay = (
                            settings.llm_retry_delay_seconds
                            * (2 ** (attempt - 1))
                        )

                        print(
                            (
                                f"Retrying verifier in "
                                f"{delay:.1f} seconds..."
                            )
                        )

                        time.sleep(
                            delay
                        )

            print(
                (
                    "❌ Verifier failed after "
                    f"{max_attempts} attempts."
                )
            )

            if last_error:

                print(
                    f"Final verifier error: "
                    f"{last_error}"
                )

            return VerifiedFindingsOutput(
                findings=[]
            )

    # ==========================================================
    # WRITING
    # ==========================================================

    def _run_writing_stage(
        self,
        topic: str,
        verified_findings,
    ) -> WriterNarrative:

        with pipeline_logger.track(
            "writing_stage",
            run_id=self._run_id,
            metadata={
                "verified_findings": len(
                    verified_findings
                ),
            },
        ):

            max_attempts = max(
                1,
                settings.llm_max_retries,
            )

            last_error: Exception | None = None

            for attempt in range(
                1,
                max_attempts + 1,
            ):

                print(
                    "\n"
                    "========== WRITER ATTEMPT "
                    f"{attempt}/{max_attempts} =========="
                )

                try:

                    agent = (
                        build_writer_agent()
                    )

                    task = (
                        build_writing_task(
                            agent,
                            topic,
                            verified_findings,
                        )
                    )

                    crew = Crew(
                        agents=[agent],
                        tasks=[task],
                        process=Process.sequential,
                        verbose=False,
                    )

                    result = crew.kickoff()

                    if result.pydantic is None:

                        raise RuntimeError(
                            "Writer returned no structured output."
                        )

                    if not isinstance(
                        result.pydantic,
                        WriterNarrative,
                    ):

                        raise TypeError(
                            (
                                "Writer returned unexpected "
                                "output type: "
                                f"{type(result.pydantic).__name__}"
                            )
                        )

                    print(
                        (
                            "✓ Writer succeeded on attempt "
                            f"{attempt}"
                        )
                    )

                    return result.pydantic

                except Exception as exc:

                    last_error = exc

                    print(
                        "\n"
                        "========== WRITER ERROR =========="
                    )

                    print(
                        f"Attempt: "
                        f"{attempt}/{max_attempts}"
                    )

                    print(
                        f"Error type: "
                        f"{type(exc).__name__}"
                    )

                    print(
                        f"Error: "
                        f"{exc}"
                    )

                    print(
                        "===================================\n"
                    )

                    if attempt < max_attempts:

                        delay = (
                            settings.llm_retry_delay_seconds
                            * (2 ** (attempt - 1))
                        )

                        print(
                            (
                                f"Retrying Writer in "
                                f"{delay:.1f} seconds..."
                            )
                        )

                        time.sleep(
                            delay
                        )

            print(
                (
                    "❌ Writer failed after "
                    f"{max_attempts} attempts."
                )
            )

            if last_error:

                print(
                    f"Final Writer error: "
                    f"{last_error}"
                )

            return WriterNarrative()

    # ==========================================================
    # REPORT
    # ==========================================================

    def _build_and_validate_report(
        self,
        topic,
        verified_findings,
        narrative,
    ):

        attempt_narrative = narrative

        last_validation_issues: list[str] = []

        for attempt in range(
            MAX_WRITER_RETRIES + 1
        ):

            report = build_report_model(
                topic,
                verified_findings,
                attempt_narrative,
                self._last_bundle,
            )

            markdown_report = (
                render_markdown(
                    report
                )
            )

            with pipeline_logger.track(
                "report_validation",
                run_id=self._run_id,
                metadata={
                    "attempt": attempt + 1,
                    "planned_questions": (
                        report.planned_question_count
                    ),
                    "answered_questions": (
                        report.answered_question_count
                    ),
                    "report_status": (
                        report.status
                    ),
                },
            ):

                validation_result = (
                    validate_report(
                        report,
                        markdown_report,
                    )
                )

            if validation_result.ok:

                return (
                    report,
                    markdown_report,
                )

            last_validation_issues = (
                list(
                    validation_result.issues
                )
            )

            print(
                (
                    f"Report validation failed "
                    f"on attempt {attempt + 1}:"
                )
            )

            for issue in (
                validation_result.issues
            ):

                print(
                    f"  - {issue}"
                )

            if attempt < MAX_WRITER_RETRIES:

                print(
                    "Retrying Writer."
                )

                attempt_narrative = (
                    self._run_writing_stage(
                        topic,
                        verified_findings,
                    )
                )

        # ======================================================
        # FINAL VALIDATION FAILURE
        # ======================================================
        #
        # Do not silently publish a report that failed the
        # structural validation boundary.
        # ======================================================

        raise RuntimeError(
            "Final report validation failed after "
            f"{MAX_WRITER_RETRIES + 1} attempts: "
            + "; ".join(
                last_validation_issues
            )
        )


# ============================================================
# HELPERS
# ============================================================


def _format_research_plan(
    plan: ResearchPlanOutput,
) -> str:

    lines = [
        (
            "Research Framing:\n"
            f"{plan.framing}"
        ),
        "",
        "Research Questions:",
    ]

    for index, question in enumerate(
        plan.questions,
        start=1,
    ):

        lines.append(
            f"{index}. {question}"
        )

    return "\n".join(
        lines
    )


def _verified_findings_debug_text(
    verified: VerifiedFindingsOutput,
) -> str:

    if not verified.findings:

        return "(no verified findings)"

    return "\n\n".join(
        (
            f"Q: {finding.research_question}\n"
            f"Finding: {finding.finding}\n"
            f"Confidence: {finding.confidence}\n"
            f"Verification: "
            f"{finding.verification_status}\n"
            f"Sources: "
            f"{', '.join(finding.source_ids)}"
        )
        for finding in verified.findings
    )


def _slugify(
    text: str,
) -> str:

    slug = "".join(
        c.lower()
        if c.isalnum()
        else "-"
        for c in text
    ).strip("-")

    while "--" in slug:

        slug = slug.replace(
            "--",
            "-",
        )

    timestamp = int(
        time.time()
    )

    return (
        f"{slug[:50] or 'report'}"
        f"-{timestamp}"
    )


def _safe_output_path(
    filename: str,
    run_id: Optional[str] = None,
) -> Path:
    """
    Resolve an output filename strictly inside settings.output_dir.

    When `run_id` is provided, files are namespaced under
    `output_dir/<run_id>/` so that concurrent runs (from different
    users or browser tabs) never share or collide on the same
    filename, even if they research the same topic in the same
    second.
    """

    output_dir = (
        settings.output_dir
        .resolve()
    )

    if run_id:
        output_dir = (output_dir / run_id).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)

        # Re-check containment now that we've nested one level down.
        if not str(output_dir).startswith(str(settings.output_dir.resolve())):
            raise RuntimeError("Unsafe output path detected.")

    candidate = (
        output_dir
        / filename
    ).resolve()

    try:

        candidate.relative_to(
            output_dir
        )

    except ValueError as exc:

        raise RuntimeError(
            "Unsafe output path detected."
        ) from exc

    return candidate