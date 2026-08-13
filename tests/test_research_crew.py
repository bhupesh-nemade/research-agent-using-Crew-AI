from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from crews.research_crew import ResearchCrew
from services.schemas import (
    OrganizedFinding,
    OrganizedFindingsOutput,
    ResearchPlanOutput,
    VerifiedFindingsOutput,
    WriterNarrative,
)


# ============================================================
# HELPERS
# ============================================================


def make_plan() -> ResearchPlanOutput:
    return ResearchPlanOutput(
        framing="Research framing.",
        questions=[
            "Question 1",
            "Question 2",
            "Question 3",
            "Question 4",
        ],
    )


def make_organized() -> OrganizedFindingsOutput:
    return OrganizedFindingsOutput(
        findings=[]
    )


def make_organized_with_finding() -> OrganizedFindingsOutput:
    return OrganizedFindingsOutput(
        findings=[
            OrganizedFinding(
                research_question="Question 1",
                summary="Summary.",
                evidence="Evidence.",
                source_ids=["P1"],
            )
        ]
    )


def make_verified() -> VerifiedFindingsOutput:
    return VerifiedFindingsOutput(
        findings=[]
    )


def make_narrative() -> WriterNarrative:
    return WriterNarrative(
        executive_summary="Summary.",
        research_objectives="Objectives.",
        methodology="Methodology.",
        future_outlook="Outlook.",
        recommendations="Recommendations.",
        limitations="Limitations.",
        conclusion="Conclusion.",
    )


# ============================================================
# PLANNER
# ============================================================


@patch("crews.research_crew.Crew")
@patch("crews.research_crew.build_planning_task")
@patch("crews.research_crew.build_planner_agent")
def test_planner_returns_structured_output(
    mock_agent,
    mock_task,
    mock_crew,
):

    mock_result = SimpleNamespace(
        pydantic=make_plan()
    )

    mock_crew_instance = Mock()

    mock_crew_instance.kickoff.return_value = (
        mock_result
    )

    mock_crew.return_value = (
        mock_crew_instance
    )

    crew = ResearchCrew()

    result = crew._run_planning_stage(
        "Electric Vehicles"
    )

    assert isinstance(
        result,
        ResearchPlanOutput,
    )

    assert len(result.questions) == 4


@patch("crews.research_crew.Crew")
@patch("crews.research_crew.build_planning_task")
@patch("crews.research_crew.build_planner_agent")
def test_planner_rejects_invalid_question_count(
    mock_agent,
    mock_task,
    mock_crew,
):

    # Do NOT construct ResearchPlanOutput here with 3 questions,
    # because the Pydantic model itself requires 4-6 questions.
    #
    # Instead, simulate CrewAI returning an invalid object that
    # bypasses the Pydantic constraint.
    invalid_plan = SimpleNamespace(
        framing="Research framing.",
        questions=[
            "Question 1",
            "Question 2",
            "Question 3",
        ],
    )

    mock_result = SimpleNamespace(
        pydantic=invalid_plan
    )

    mock_crew_instance = Mock()

    mock_crew_instance.kickoff.return_value = (
        mock_result
    )

    mock_crew.return_value = (
        mock_crew_instance
    )

    crew = ResearchCrew()

    with pytest.raises(
        RuntimeError,
        match="Expected 4 to 6",
    ):

        crew._run_planning_stage(
            "Electric Vehicles"
        )


@patch("crews.research_crew.Crew")
@patch("crews.research_crew.build_planning_task")
@patch("crews.research_crew.build_planner_agent")
def test_planner_rejects_missing_structured_output(
    mock_agent,
    mock_task,
    mock_crew,
):

    mock_result = SimpleNamespace(
        pydantic=None
    )

    mock_crew_instance = Mock()

    mock_crew_instance.kickoff.return_value = (
        mock_result
    )

    mock_crew.return_value = (
        mock_crew_instance
    )

    crew = ResearchCrew()

    with pytest.raises(
        RuntimeError,
        match="Planner failed",
    ):

        crew._run_planning_stage(
            "Electric Vehicles"
        )


# ============================================================
# RESEARCHER RETRY
# ============================================================


@patch("crews.research_crew.time.sleep")
@patch("crews.research_crew.Crew")
@patch("crews.research_crew.build_research_organization_task")
@patch("crews.research_crew.build_researcher_agent")
def test_researcher_retries_after_failure(
    mock_agent,
    mock_task,
    mock_crew,
    mock_sleep,
):

    failed_crew = Mock()

    failed_crew.kickoff.side_effect = (
        RuntimeError("LLM failure")
    )

    successful_crew = Mock()

    successful_crew.kickoff.return_value = (
        SimpleNamespace(
            pydantic=make_organized(),
            raw="structured",
        )
    )

    mock_crew.side_effect = [
        failed_crew,
        successful_crew,
    ]

    crew = ResearchCrew()

    with patch.object(
        __import__(
            "crews.research_crew",
            fromlist=["settings"],
        ).settings,
        "llm_max_retries",
        2,
    ):

        result = (
            crew._run_research_organization_stage(
                assigned_question="Question 1",
                raw_material="Evidence",
            )
        )

    assert isinstance(
        result,
        OrganizedFindingsOutput,
    )

    assert result.findings == []

    assert mock_crew.call_count == 2
    assert mock_sleep.call_count == 1


@patch("crews.research_crew.time.sleep")
@patch("crews.research_crew.Crew")
@patch("crews.research_crew.build_research_organization_task")
@patch("crews.research_crew.build_researcher_agent")
def test_researcher_returns_empty_after_all_retries_fail(
    mock_agent,
    mock_task,
    mock_crew,
    mock_sleep,
):

    failed_crew = Mock()

    failed_crew.kickoff.side_effect = (
        RuntimeError("LLM failure")
    )

    mock_crew.return_value = (
        failed_crew
    )

    crew = ResearchCrew()

    with patch.object(
        __import__(
            "crews.research_crew",
            fromlist=["settings"],
        ).settings,
        "llm_max_retries",
        3,
    ):

        result = (
            crew._run_research_organization_stage(
                assigned_question="Question 1",
                raw_material="Evidence",
            )
        )

    assert isinstance(
        result,
        OrganizedFindingsOutput,
    )

    assert result.findings == []

    assert mock_crew.call_count == 3
    assert mock_sleep.call_count == 2


@patch("crews.research_crew.Crew")
@patch("crews.research_crew.build_research_organization_task")
@patch("crews.research_crew.build_researcher_agent")
def test_researcher_rejects_unexpected_output_type(
    mock_agent,
    mock_task,
    mock_crew,
):

    mock_crew_instance = Mock()

    mock_crew_instance.kickoff.return_value = (
        SimpleNamespace(
            pydantic=make_plan()
        )
    )

    mock_crew.return_value = (
        mock_crew_instance
    )

    crew = ResearchCrew()

    result = (
        crew._run_research_organization_stage(
            assigned_question="Question 1",
            raw_material="Evidence",
        )
    )

    assert isinstance(
        result,
        OrganizedFindingsOutput,
    )

    assert result.findings == []


# ============================================================
# VERIFIER
# ============================================================


@patch("crews.research_crew.Crew")
@patch("crews.research_crew.build_verification_task")
@patch("crews.research_crew.build_verifier_agent")
def test_verifier_returns_structured_output(
    mock_agent,
    mock_task,
    mock_crew,
):

    mock_crew_instance = Mock()

    mock_crew_instance.kickoff.return_value = (
        SimpleNamespace(
            pydantic=make_verified()
        )
    )

    mock_crew.return_value = (
        mock_crew_instance
    )

    crew = ResearchCrew()

    crew._source_evidence_by_id = {
        "P1": "Evidence"
    }

    result = crew._run_verification_stage(
        make_organized_with_finding()
    )

    assert isinstance(
        result,
        VerifiedFindingsOutput,
    )


@patch("crews.research_crew.Crew")
@patch("crews.research_crew.build_verification_task")
@patch("crews.research_crew.build_verifier_agent")
def test_verifier_handles_no_organized_findings(
    mock_agent,
    mock_task,
    mock_crew,
):

    crew = ResearchCrew()

    result = crew._run_verification_stage(
        make_organized()
    )

    assert isinstance(
        result,
        VerifiedFindingsOutput,
    )

    assert result.findings == []

    mock_crew.assert_not_called()


@patch("crews.research_crew.time.sleep")
@patch("crews.research_crew.Crew")
@patch("crews.research_crew.build_verification_task")
@patch("crews.research_crew.build_verifier_agent")
def test_verifier_retries_after_failure(
    mock_agent,
    mock_task,
    mock_crew,
    mock_sleep,
):

    failed_crew = Mock()

    failed_crew.kickoff.side_effect = (
        RuntimeError(
            "Verifier failure"
        )
    )

    successful_crew = Mock()

    successful_crew.kickoff.return_value = (
        SimpleNamespace(
            pydantic=make_verified()
        )
    )

    mock_crew.side_effect = [
        failed_crew,
        successful_crew,
    ]

    crew = ResearchCrew()

    crew._source_evidence_by_id = {
        "P1": "Original evidence"
    }

    with patch.object(
        __import__(
            "crews.research_crew",
            fromlist=["settings"],
        ).settings,
        "llm_max_retries",
        2,
    ):

        result = (
            crew._run_verification_stage(
                make_organized_with_finding()
            )
        )

    assert isinstance(
        result,
        VerifiedFindingsOutput,
    )

    assert result.findings == []

    assert mock_crew.call_count == 2
    assert mock_sleep.call_count == 1


# ============================================================
# WRITER
# ============================================================


@patch("crews.research_crew.Crew")
@patch("crews.research_crew.build_writing_task")
@patch("crews.research_crew.build_writer_agent")
def test_writer_returns_structured_output(
    mock_agent,
    mock_task,
    mock_crew,
):

    mock_crew_instance = Mock()

    mock_crew_instance.kickoff.return_value = (
        SimpleNamespace(
            pydantic=make_narrative()
        )
    )

    mock_crew.return_value = (
        mock_crew_instance
    )

    crew = ResearchCrew()

    result = crew._run_writing_stage(
        "Electric Vehicles",
        [],
    )

    assert isinstance(
        result,
        WriterNarrative,
    )


@patch("crews.research_crew.time.sleep")
@patch("crews.research_crew.Crew")
@patch("crews.research_crew.build_writing_task")
@patch("crews.research_crew.build_writer_agent")
def test_writer_retries_after_failure(
    mock_agent,
    mock_task,
    mock_crew,
    mock_sleep,
):

    failed_crew = Mock()

    failed_crew.kickoff.side_effect = (
        RuntimeError(
            "Writer failure"
        )
    )

    successful_crew = Mock()

    successful_crew.kickoff.return_value = (
        SimpleNamespace(
            pydantic=make_narrative()
        )
    )

    mock_crew.side_effect = [
        failed_crew,
        successful_crew,
    ]

    crew = ResearchCrew()

    with patch.object(
        __import__(
            "crews.research_crew",
            fromlist=["settings"],
        ).settings,
        "llm_max_retries",
        2,
    ):

        result = crew._run_writing_stage(
            "Electric Vehicles",
            [],
        )

    assert isinstance(
        result,
        WriterNarrative,
    )

    assert mock_crew.call_count == 2
    assert mock_sleep.call_count == 1


@patch("crews.research_crew.time.sleep")
@patch("crews.research_crew.Crew")
@patch("crews.research_crew.build_writing_task")
@patch("crews.research_crew.build_writer_agent")
def test_writer_returns_empty_narrative_after_retries(
    mock_agent,
    mock_task,
    mock_crew,
    mock_sleep,
):

    failed_crew = Mock()

    failed_crew.kickoff.side_effect = (
        RuntimeError(
            "Writer failure"
        )
    )

    mock_crew.return_value = (
        failed_crew
    )

    crew = ResearchCrew()

    with patch.object(
        __import__(
            "crews.research_crew",
            fromlist=["settings"],
        ).settings,
        "llm_max_retries",
        2,
    ):

        result = crew._run_writing_stage(
            "Electric Vehicles",
            [],
        )

    assert isinstance(
        result,
        WriterNarrative,
    )

    assert (
        result.executive_summary
        == ""
    )

    assert mock_crew.call_count == 2
    assert mock_sleep.call_count == 1


# ============================================================
# REPORT VALIDATION
# ============================================================


@patch("crews.research_crew.validate_report")
@patch("crews.research_crew.render_markdown")
@patch("crews.research_crew.build_report_model")
def test_report_validation_accepts_valid_report(
    mock_build_report,
    mock_render,
    mock_validate,
):

    fake_report = Mock()

    fake_report.status = (
        "COMPLETED"
    )

    fake_report.planned_question_count = 4
    fake_report.answered_question_count = 4

    mock_build_report.return_value = (
        fake_report
    )

    mock_render.return_value = (
        "valid markdown"
    )

    mock_validate.return_value = (
        SimpleNamespace(
            ok=True,
            issues=[],
        )
    )

    crew = ResearchCrew()

    crew._last_bundle = Mock()

    result = (
        crew._build_and_validate_report(
            topic="EV",
            verified_findings=[],
            narrative=make_narrative(),
        )
    )

    assert result[0] is fake_report
    assert result[1] == (
        "valid markdown"
    )

    mock_validate.assert_called_once()


@patch("crews.research_crew.validate_report")
@patch("crews.research_crew.render_markdown")
@patch("crews.research_crew.build_report_model")
@patch.object(
    ResearchCrew,
    "_run_writing_stage",
)
def test_report_validation_retries_writer(
    mock_writing_stage,
    mock_build_report,
    mock_render,
    mock_validate,
):

    first_report = Mock()

    first_report.status = (
        "COMPLETED_WITH_WARNINGS"
    )

    first_report.planned_question_count = 4
    first_report.answered_question_count = 3

    second_report = Mock()

    second_report.status = (
        "COMPLETED"
    )

    second_report.planned_question_count = 4
    second_report.answered_question_count = 4

    mock_build_report.side_effect = [
        first_report,
        second_report,
    ]

    mock_render.return_value = (
        "markdown"
    )

    mock_validate.side_effect = [
        SimpleNamespace(
            ok=False,
            issues=[
                "validation failure"
            ],
        ),
        SimpleNamespace(
            ok=True,
            issues=[],
        ),
    ]

    mock_writing_stage.return_value = (
        make_narrative()
    )

    crew = ResearchCrew()

    crew._last_bundle = Mock()

    result = (
        crew._build_and_validate_report(
            topic="EV",
            verified_findings=[],
            narrative=make_narrative(),
        )
    )

    assert result[0] is second_report

    assert (
        mock_writing_stage.call_count
        == 1
    )

    assert (
        mock_validate.call_count
        == 2
    )


@patch("crews.research_crew.validate_report")
@patch("crews.research_crew.render_markdown")
@patch("crews.research_crew.build_report_model")
def test_report_validation_fails_after_retry_limit(
    mock_build_report,
    mock_render,
    mock_validate,
):

    report = Mock()

    report.status = (
        "COMPLETED_WITH_WARNINGS"
    )

    report.planned_question_count = 4
    report.answered_question_count = 3

    mock_build_report.return_value = (
        report
    )

    mock_render.return_value = (
        "markdown"
    )

    mock_validate.return_value = (
        SimpleNamespace(
            ok=False,
            issues=[
                "validation failure"
            ],
        )
    )

    crew = ResearchCrew()

    crew._last_bundle = Mock()

    with patch.object(
        ResearchCrew,
        "_run_writing_stage",
        return_value=make_narrative(),
    ):

        with pytest.raises(
            RuntimeError,
            match="Final report validation failed",
        ):

            crew._build_and_validate_report(
                topic="EV",
                verified_findings=[],
                narrative=make_narrative(),
            )


# ============================================================
# SAFE OUTPUT PATH
# ============================================================


def test_safe_output_path_stays_inside_output_directory():

    from config import settings
    from crews.research_crew import (
        _safe_output_path,
    )

    path = _safe_output_path(
        "report.pdf"
    )

    assert path.parent == (
        settings.output_dir.resolve()
    )


def test_safe_output_path_rejects_path_traversal():

    from crews.research_crew import (
        _safe_output_path,
    )

    with pytest.raises(
        RuntimeError,
        match="Unsafe output path",
    ):

        _safe_output_path(
            "../../outside.pdf"
        )


# ============================================================
# SOURCE ID SANITIZATION
# ============================================================


def test_sanitize_organized_findings_removes_unknown_source_ids():

    crew = ResearchCrew()

    crew._source_evidence_by_id = {
        "P1": "Evidence 1",
        "P2": "Evidence 2",
    }

    organized = OrganizedFindingsOutput(
        findings=[
            OrganizedFinding(
                research_question="Question 1",
                summary="Summary",
                evidence="Evidence",
                source_ids=[
                    "P1",
                    "P999",
                    "INVALID",
                ],
            )
        ]
    )

    result = (
        crew._sanitize_organized_findings(
            organized
        )
    )

    assert len(
        result.findings
    ) == 1

    assert (
        result.findings[0].source_ids
        == ["P1"]
    )


def test_sanitize_organized_findings_drops_finding_without_valid_sources():

    crew = ResearchCrew()

    crew._source_evidence_by_id = {
        "P1": "Evidence 1",
    }

    organized = OrganizedFindingsOutput(
        findings=[
            OrganizedFinding(
                research_question="Question 1",
                summary="Summary",
                evidence="Evidence",
                source_ids=[
                    "P999",
                ],
            )
        ]
    )

    result = (
        crew._sanitize_organized_findings(
            organized
        )
    )

    assert result.findings == []