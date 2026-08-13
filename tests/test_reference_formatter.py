from datetime import datetime

from services.reference_formatter import (
    build_appendix,
    build_evidence_index,
    build_reference_list,
    format_citations,
    resolve_source_ids,
)

from services.schemas import (
    ArxivPaper,
    ResearchBundle,
    SearchResult,
    ScrapedPage,
    SourceReference,
    WikipediaSummary,
)


def make_bundle() -> ResearchBundle:
    return ResearchBundle(
        topic="EV",
        research_questions=[
            "Question 1",
            "Question 2",
        ],
        search_results=[
            SearchResult(
                title="Search Result",
                url="https://example.com/search",
                domain="example.com",
                research_question="Question 1",
                search_query="ev",
                retrieved_at=datetime.utcnow(),
            )
        ],
        pages=[
            ScrapedPage(
                title="Page One",
                url="https://example.com/page1",
                domain="example.com",
                content="content",
                success=True,
                characters=100,
                research_question="Question 1",
                source_id="P1",
                retrieved_at=datetime.utcnow(),
            ),
            ScrapedPage(
                title="Page Two",
                url="https://example.org/page2",
                domain="example.org",
                content="content",
                success=True,
                characters=200,
                research_question="Question 2",
                source_id="P2",
                retrieved_at=datetime.utcnow(),
            ),
            ScrapedPage(
                title="Failed Page",
                url="https://blocked.example/page",
                domain="blocked.example",
                content="",
                success=False,
                error="403",
                research_question="Question 1",
                source_id=None,
                retrieved_at=datetime.utcnow(),
            ),
            # Successful page without a Python-assigned ID.
            ScrapedPage(
                title="Unsafe Page",
                url="https://example.net/page",
                domain="example.net",
                content="content",
                success=True,
                characters=50,
                research_question="Question 1",
                source_id=None,
                retrieved_at=datetime.utcnow(),
            ),
        ],
        wikipedia=WikipediaSummary(
            title="EV Wikipedia",
            summary="background",
            url="https://en.wikipedia.org/wiki/Electric_car",
            found=True,
        ),
        arxiv_papers=[
            ArxivPaper(
                title="EV Research",
                summary="research",
                url="https://arxiv.org/abs/1234.5678",
            )
        ],
    )


# ============================================================
# EVIDENCE INDEX
# ============================================================


def test_webpage_source_ids_are_not_regenerated():

    bundle = make_bundle()

    index = build_evidence_index(
        bundle
    )

    assert "P1" in index
    assert "P2" in index

    # Successful page without a Python-assigned ID must not
    # receive a generated ID.
    assert all(
        item.url != "https://example.net/page"
        for item in index.values()
    )


def test_failed_webpage_is_not_citable():

    bundle = make_bundle()

    index = build_evidence_index(
        bundle
    )

    assert all(
        item.url != "https://blocked.example/page"
        for item in index.values()
    )


def test_search_wikipedia_and_arxiv_ids_exist():

    bundle = make_bundle()

    index = build_evidence_index(
        bundle
    )

    assert "S1" in index
    assert "W1" in index
    assert "A1" in index


# ============================================================
# SOURCE RESOLUTION
# ============================================================


def test_unknown_source_ids_are_ignored():

    bundle = make_bundle()

    index = build_evidence_index(
        bundle
    )

    resolved = resolve_source_ids(
        ["P1", "P999", "INVALID"],
        index,
    )

    assert len(resolved) == 1
    assert resolved[0].source_id == "P1"


def test_source_id_matching_is_case_insensitive():

    bundle = make_bundle()

    index = build_evidence_index(
        bundle
    )

    resolved = resolve_source_ids(
        ["p1"],
        index,
    )

    assert len(resolved) == 1
    assert resolved[0].source_id == "P1"


def test_duplicate_urls_are_removed():

    source1 = SourceReference(
        source_id="P1",
        title="Page 1",
        url="https://example.com/page",
        domain="example.com",
        source_type="webpage",
        retrieved_at=datetime.utcnow(),
    )

    source2 = SourceReference(
        source_id="P2",
        title="Same Page",
        url="https://example.com/page",
        domain="example.com",
        source_type="webpage",
        retrieved_at=datetime.utcnow(),
    )

    bundle = make_bundle()

    index = build_evidence_index(
        bundle
    )

    resolved = resolve_source_ids(
        ["P1", "P1"],
        index,
    )

    assert len(resolved) == 1


# ============================================================
# REFERENCE LIST
# ============================================================


def test_reference_list_contains_only_finding_sources():

    bundle = make_bundle()

    source1 = SourceReference(
        source_id="P1",
        title="Page 1",
        url="https://example.com/page1",
        domain="example.com",
        source_type="webpage",
        retrieved_at=datetime.utcnow(),
    )

    references = build_reference_list(
        findings_sources=[
            [source1]
        ],
        bundle=bundle,
    )

    assert len(references) == 1

    assert (
        references[0].url
        == "https://example.com/page1"
    )


def test_unused_wikipedia_is_not_added():

    bundle = make_bundle()

    source1 = SourceReference(
        source_id="P1",
        title="Page 1",
        url="https://example.com/page1",
        domain="example.com",
        source_type="webpage",
        retrieved_at=datetime.utcnow(),
    )

    references = build_reference_list(
        findings_sources=[
            [source1]
        ],
        bundle=bundle,
    )

    assert all(
        reference.url
        != bundle.wikipedia.url
        for reference in references
    )


def test_unused_arxiv_is_not_added():

    bundle = make_bundle()

    source1 = SourceReference(
        source_id="P1",
        title="Page 1",
        url="https://example.com/page1",
        domain="example.com",
        source_type="webpage",
        retrieved_at=datetime.utcnow(),
    )

    references = build_reference_list(
        findings_sources=[
            [source1]
        ],
        bundle=bundle,
    )

    assert all(
        reference.url
        != bundle.arxiv_papers[0].url
        for reference in references
    )


def test_reference_numbers_are_sequential():

    bundle = make_bundle()

    source1 = SourceReference(
        source_id="P1",
        title="Page 1",
        url="https://example.com/page1",
        domain="example.com",
        source_type="webpage",
        retrieved_at=datetime.utcnow(),
    )

    source2 = SourceReference(
        source_id="P2",
        title="Page 2",
        url="https://example.org/page2",
        domain="example.org",
        source_type="webpage",
        retrieved_at=datetime.utcnow(),
    )

    references = build_reference_list(
        findings_sources=[
            [source1, source2]
        ],
        bundle=bundle,
    )

    assert [
        reference.ref_number
        for reference in references
    ] == [1, 2]


# ============================================================
# APPENDIX
# ============================================================


def test_appendix_contains_success_and_failed_pages():

    bundle = make_bundle()

    appendix = build_appendix(
        bundle
    )

    assert len(appendix) == 4

    statuses = {
        entry.status
        for entry in appendix
    }

    assert "Success" in statuses
    assert "Failed" in statuses


def test_appendix_preserves_python_source_id():

    bundle = make_bundle()

    appendix = build_appendix(
        bundle
    )

    successful_entry = next(
        entry
        for entry in appendix
        if entry.url
        == "https://example.com/page1"
    )

    assert successful_entry.source_id == "P1"


# ============================================================
# CITATIONS
# ============================================================


def test_format_citations():

    sources = [
        SourceReference(
            source_id="P1",
            title="Page 1",
            url="https://example.com/1",
            domain="example.com",
            source_type="webpage",
            retrieved_at=datetime.utcnow(),
            ref_number=1,
        ),
        SourceReference(
            source_id="P2",
            title="Page 2",
            url="https://example.com/2",
            domain="example.com",
            source_type="webpage",
            retrieved_at=datetime.utcnow(),
            ref_number=3,
        ),
    ]

    assert (
        format_citations(sources)
        == "[1][3]"
    )


def test_format_citations_ignores_unassigned_reference_numbers():

    sources = [
        SourceReference(
            source_id="P1",
            title="Page 1",
            url="https://example.com/1",
            domain="example.com",
            source_type="webpage",
            retrieved_at=datetime.utcnow(),
            ref_number=0,
        ),
        SourceReference(
            source_id="P2",
            title="Page 2",
            url="https://example.com/2",
            domain="example.com",
            source_type="webpage",
            retrieved_at=datetime.utcnow(),
            ref_number=2,
        ),
    ]

    assert (
        format_citations(sources)
        == "[2]"
    )