from datetime import datetime

from services.report_builder import (
    build_report_model,
    render_markdown,
)

from services.schemas import (
    ResearchBundle,
    ResearchFinding,
    SourceReference,
    VerifiedFinding,
    WriterNarrative,
)


# ============================================================
# TEST DATA HELPERS
# ============================================================


def make_source(
    source_id: str = "P1",
    ref_number: int = 1,
    url: str = "https://example.com/source",
) -> SourceReference:

    return SourceReference(
        source_id=source_id,
        title="Example Source",
        url=url,
        domain="example.com",
        source_type="webpage",
        retrieved_at=datetime.utcnow(),
        characters=100,
        ref_number=ref_number,
    )


def make_verified_finding(
    question: str = "Question 1",
    source_ids: list[str] | None = None,
    confidence: str = "High",
    verification_status: str = "SUPPORTED",
) -> VerifiedFinding:

    return VerifiedFinding(
        research_question=question,
        finding="The finding is supported by the supplied evidence.",
        evidence="The source contains the relevant supporting evidence.",
        analysis="The evidence supports the finding.",
        confidence=confidence,
        verification_status=verification_status,
        source_ids=(
            source_ids
            if source_ids is not None
            else ["P1"]
        ),
    )


def make_narrative() -> WriterNarrative:

    return WriterNarrative(
        executive_summary=(
            "This report summarizes the verified research findings."
        ),
        research_objectives=(
            "The research evaluates the assigned questions."
        ),
        methodology=(
            "Evidence was collected, organized, and independently verified."
        ),
        future_outlook=(
            "The evidence indicates a measurable future trend."
        ),
        recommendations=(
            "Organizations should consider the available evidence."
        ),
        limitations=(
            "The research is limited to the supplied evidence."
        ),
        conclusion=(
            "The supplied evidence supports the reported findings."
        ),
    )


def make_bundle() -> ResearchBundle:

    return ResearchBundle(
        topic="Electric Vehicles",
        research_questions=[
            "Question 1",
            "Question 2",
        ],
    )


def make_bundle_with_sources() -> ResearchBundle:

    bundle = ResearchBundle(
        topic="Electric Vehicles",
        research_questions=[
            "Question 1",
            "Question 2",
        ],
    )

    # Successful webpage with deterministic Source ID.
    from services.schemas import ScrapedPage

    bundle.pages = [
        ScrapedPage(
            title="Example Source",
            url="https://example.com/source",
            domain="example.com",
            content="Evidence",
            success=True,
            characters=100,
            research_question="Question 1",
            source_id="P1",
            retrieved_at=datetime.utcnow(),
        )
    ]

    return bundle


# ============================================================
# BASIC REPORT BUILDING
# ============================================================


def test_build_report_model_returns_report():

    bundle = make_bundle_with_sources()

    verified = [
        make_verified_finding(
            question="Question 1",
            source_ids=["P1"],
        )
    ]

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    assert report.topic == "Electric Vehicles"
    assert report.title == (
        "AI Research Report: Electric Vehicles"
    )


def test_report_contains_planned_questions():

    bundle = make_bundle_with_sources()

    verified = [
        make_verified_finding(
            question="Question 1",
            source_ids=["P1"],
        )
    ]

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    assert report.research_questions == [
        "Question 1",
        "Question 2",
    ]


# ============================================================
# QUESTION COVERAGE
# ============================================================


def test_all_questions_answered_produces_completed_status():

    bundle = make_bundle_with_sources()

    # For this test, both questions need usable source IDs.
    from services.schemas import ScrapedPage

    bundle.pages.append(
        ScrapedPage(
            title="Second Source",
            url="https://example.org/source",
            domain="example.org",
            content="Evidence",
            success=True,
            characters=100,
            research_question="Question 2",
            source_id="P2",
            retrieved_at=datetime.utcnow(),
        )
    )

    verified = [
        make_verified_finding(
            question="Question 1",
            source_ids=["P1"],
        ),
        make_verified_finding(
            question="Question 2",
            source_ids=["P2"],
        ),
    ]

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    assert report.status == "COMPLETED"
    assert report.planned_question_count == 2
    assert report.answered_question_count == 2
    assert report.unanswered_questions == []


def test_missing_question_produces_warning_status():

    bundle = make_bundle_with_sources()

    verified = [
        make_verified_finding(
            question="Question 1",
            source_ids=["P1"],
        )
    ]

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    assert report.status == (
        "COMPLETED_WITH_WARNINGS"
    )

    assert report.planned_question_count == 2
    assert report.answered_question_count == 1

    assert report.unanswered_questions == [
        "Question 2"
    ]


def test_no_verified_findings_produces_failed_status():

    bundle = make_bundle()

    verified: list[VerifiedFinding] = []

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    assert report.status == "FAILED"

    assert report.planned_question_count == 2
    assert report.answered_question_count == 0
    assert report.unanswered_questions == [
        "Question 1",
        "Question 2",
    ]


# ============================================================
# FINDING / SOURCE RESOLUTION
# ============================================================


def test_verified_source_id_is_resolved():

    bundle = make_bundle_with_sources()

    verified = [
        make_verified_finding(
            question="Question 1",
            source_ids=["P1"],
        )
    ]

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    assert len(report.findings) == 1

    finding = report.findings[0]

    assert len(finding.sources) == 1
    assert finding.sources[0].source_id == "P1"
    assert finding.sources[0].url == (
        "https://example.com/source"
    )


def test_unknown_source_id_is_not_resolved():

    bundle = make_bundle_with_sources()

    verified = [
        make_verified_finding(
            question="Question 1",
            source_ids=["P999"],
        )
    ]

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    assert len(report.findings) == 1

    finding = report.findings[0]

    assert finding.sources == []


def test_missing_sources_downgrades_confidence():

    bundle = make_bundle_with_sources()

    verified = [
        make_verified_finding(
            question="Question 1",
            source_ids=["P999"],
            confidence="High",
        )
    ]

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    assert report.findings[0].confidence == "Low"


# ============================================================
# REFERENCES
# ============================================================


def test_references_are_created_from_used_sources():

    bundle = make_bundle_with_sources()

    verified = [
        make_verified_finding(
            question="Question 1",
            source_ids=["P1"],
        )
    ]

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    assert len(report.references) == 1

    reference = report.references[0]

    assert reference.source_id == "P1"
    assert reference.ref_number == 1
    assert reference.url == (
        "https://example.com/source"
    )


def test_reference_numbers_are_sequential():

    bundle = make_bundle_with_sources()

    from services.schemas import ScrapedPage

    bundle.pages.append(
        ScrapedPage(
            title="Second Source",
            url="https://example.org/source",
            domain="example.org",
            content="Evidence",
            success=True,
            characters=100,
            research_question="Question 2",
            source_id="P2",
            retrieved_at=datetime.utcnow(),
        )
    )

    verified = [
        make_verified_finding(
            question="Question 1",
            source_ids=["P1"],
        ),
        make_verified_finding(
            question="Question 2",
            source_ids=["P2"],
        ),
    ]

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    assert [
        reference.ref_number
        for reference in report.references
    ] == [1, 2]


# ============================================================
# NARRATIVE
# ============================================================


def test_narrative_fields_are_preserved():

    bundle = make_bundle_with_sources()

    narrative = make_narrative()

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=[
            make_verified_finding(
                question="Question 1",
                source_ids=["P1"],
            )
        ],
        narrative=narrative,
        bundle=bundle,
    )

    assert (
        report.methodology
        == narrative.methodology
    )

    assert (
        report.future_outlook
        == narrative.future_outlook
    )

    assert (
        report.recommendations
        == narrative.recommendations
    )

    assert (
        report.conclusion
        == narrative.conclusion
    )


# ============================================================
# MARKDOWN RENDERING
# ============================================================


def test_render_markdown_contains_required_sections():

    bundle = make_bundle_with_sources()

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=[
            make_verified_finding(
                question="Question 1",
                source_ids=["P1"],
            )
        ],
        narrative=make_narrative(),
        bundle=bundle,
    )

    markdown = render_markdown(
        report
    )

    required_sections = [
        "## Executive Summary",
        "## Research Objectives",
        "## Research Questions",
        "## Methodology",
        "## Main Findings",
        "## Key Statistics",
        "## Future Outlook",
        "## Recommendations",
        "## Limitations",
        "## Conclusion",
        "## References",
        "## Appendix",
    ]

    for section in required_sections:

        assert section in markdown


def test_render_markdown_contains_report_status():

    bundle = make_bundle_with_sources()

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=[
            make_verified_finding(
                question="Question 1",
                source_ids=["P1"],
            )
        ],
        narrative=make_narrative(),
        bundle=bundle,
    )

    markdown = render_markdown(
        report
    )

    assert (
        "**Status:** "
        in markdown
    )

    assert (
        "COMPLETED_WITH_WARNINGS"
        in markdown
    )


def test_render_markdown_contains_appendix_source_link():

    bundle = make_bundle_with_sources()

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=[
            make_verified_finding(
                question="Question 1",
                source_ids=["P1"],
            )
        ],
        narrative=make_narrative(),
        bundle=bundle,
    )

    markdown = render_markdown(
        report
    )

    assert (
        "[Open ↗](https://example.com/source)"
        in markdown
    )


# ============================================================
# DETERMINISTIC SOURCE OWNERSHIP
# ============================================================


def test_llm_cannot_create_reference_from_unknown_source_id():

    bundle = make_bundle_with_sources()

    verified = [
        make_verified_finding(
            question="Question 1",
            source_ids=[
                "P1",
                "P999",
            ],
        )
    ]

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    assert len(report.references) == 1

    assert (
        report.references[0].source_id
        == "P1"
    )


def test_failed_page_is_not_added_to_references():

    bundle = make_bundle_with_sources()

    from services.schemas import ScrapedPage

    bundle.pages.append(
        ScrapedPage(
            title="Failed",
            url="https://blocked.example/source",
            domain="blocked.example",
            content="",
            success=False,
            characters=0,
            research_question="Question 1",
            source_id=None,
            retrieved_at=datetime.utcnow(),
        )
    )

    verified = [
        make_verified_finding(
            question="Question 1",
            source_ids=["P1"],
        )
    ]

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    assert all(
        reference.url
        != "https://blocked.example/source"
        for reference in report.references
    )


# ============================================================
# QUESTION CONSISTENCY
# ============================================================


def test_unanswered_question_is_not_published_as_finding():

    bundle = make_bundle_with_sources()

    verified = [
        make_verified_finding(
            question="Question 1",
            source_ids=["P1"],
        )
    ]

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    finding_questions = {
        finding.question
        for finding in report.findings
    }

    assert (
        "Question 2"
        not in finding_questions
    )


def test_render_markdown_renders_body_for_every_finding():
    """
    Regression test: render_markdown() must render the Finding /
    Evidence / Analysis / Confidence body for EVERY finding, not
    just the last one.

    This guards against a bug where the per-finding content lines
    fell outside the `for` loop due to inconsistent indentation,
    so only the final finding's data (left over from the loop
    variable after it exited) was ever appended -- every earlier
    finding rendered as an empty "### Finding N: ..." / "**Finding**"
    heading with no body at all.
    """

    bundle = make_bundle_with_sources()

    from services.schemas import ScrapedPage

    bundle.pages = [
        ScrapedPage(
            title="Source",
            url=f"https://example.com/{i}",
            domain="example.com",
            content="content",
            success=True,
            characters=100,
            research_question=f"Question {i}",
            source_id=f"P{i}",
            retrieved_at=datetime.utcnow(),
        )
        for i in range(1, 4)
    ]

    verified = [
        make_verified_finding(
            question=f"Question {i}",
            source_ids=[f"P{i}"],
        )
        for i in range(1, 4)
    ]

    # Give each finding distinct, identifiable body text.
    for i, finding in enumerate(verified, start=1):
        finding.finding = f"UNIQUE_FINDING_BODY_{i}"
        finding.evidence = f"UNIQUE_EVIDENCE_BODY_{i}"
        finding.analysis = f"UNIQUE_ANALYSIS_BODY_{i}"

    report = build_report_model(
        topic="Electric Vehicles",
        verified_findings=verified,
        narrative=make_narrative(),
        bundle=bundle,
    )

    markdown = render_markdown(report)

    for i in range(1, 4):
        assert f"UNIQUE_FINDING_BODY_{i}" in markdown, (
            f"Finding {i}'s body text is missing from the rendered "
            f"report -- only the last finding's content should never "
            f"be the only one present."
        )
        assert f"UNIQUE_EVIDENCE_BODY_{i}" in markdown
        assert f"UNIQUE_ANALYSIS_BODY_{i}" in markdown