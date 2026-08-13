from datetime import datetime
from unittest.mock import Mock, patch

from config import settings

from services.research_service import (
    ResearchService,
)

from services.schemas import (
    ResearchBundle,
    SearchResult,
    ScrapedPage,
)


# ============================================================
# HELPERS
# ============================================================


def make_service() -> ResearchService:
    return ResearchService()


def make_search_result(
    url: str,
    question: str = "Question 1",
) -> SearchResult:

    return SearchResult(
        title="Example Result",
        url=url,
        snippet="Example snippet",
        domain="example.com",
        rank=1,
        research_question=question,
        search_query="example query",
        retrieved_at=datetime.utcnow(),
    )


def make_page(
    url: str,
    success: bool = True,
    question: str = "Question 1",
) -> ScrapedPage:

    return ScrapedPage(
        title="Example Page",
        url=url,
        domain="example.com",
        content=(
            "Example content"
            if success
            else ""
        ),
        success=success,
        error=None if success else "403",
        characters=100 if success else 0,
        research_question=question,
        search_query="example query",
        retrieved_at=datetime.utcnow(),
    )


# ============================================================
# QUESTION CLEANING
# ============================================================


def test_clean_questions_removes_empty_questions():

    questions = [
        "Question 1",
        "",
        "   ",
        "Question 2",
    ]

    cleaned = (
        ResearchService._clean_questions(
            questions
        )
    )

    assert cleaned == [
        "Question 1",
        "Question 2",
    ]


def test_clean_questions_removes_duplicates():

    questions = [
        "Question 1",
        "question 1",
        " Question 1 ",
        "Question 2",
    ]

    cleaned = (
        ResearchService._clean_questions(
            questions
        )
    )

    assert cleaned == [
        "Question 1",
        "Question 2",
    ]


def test_clean_questions_normalizes_whitespace():

    questions = [
        "  What   is   EV   adoption?  ",
    ]

    cleaned = (
        ResearchService._clean_questions(
            questions
        )
    )

    assert cleaned == [
        "What is EV adoption?"
    ]


# ============================================================
# URL NORMALIZATION
# ============================================================


def test_normalize_url_lowercases_scheme_and_domain():

    result = (
        ResearchService._normalize_url(
            "HTTPS://Example.COM/Page"
        )
    )

    assert result == (
        "https://example.com/Page"
    )


def test_normalize_url_removes_trailing_slash():

    result = (
        ResearchService._normalize_url(
            "https://example.com/page/"
        )
    )

    assert result == (
        "https://example.com/page"
    )


def test_normalize_url_removes_fragment():

    result = (
        ResearchService._normalize_url(
            "https://example.com/page#section"
        )
    )

    assert result == (
        "https://example.com/page"
    )


def test_normalize_url_preserves_query_string():

    result = (
        ResearchService._normalize_url(
            "https://example.com/page?id=10"
        )
    )

    assert result == (
        "https://example.com/page?id=10"
    )


def test_normalize_url_rejects_invalid_scheme():

    result = (
        ResearchService._normalize_url(
            "javascript:alert(1)"
        )
    )

    assert result == ""


def test_normalize_url_rejects_missing_domain():

    result = (
        ResearchService._normalize_url(
            "https:///page"
        )
    )

    assert result == ""


# ============================================================
# REPLACEMENT QUERY GENERATION
# ============================================================


def test_initial_query_contains_topic_and_question():

    query = (
        ResearchService._build_initial_query(
            "Electric Vehicles",
            "What is EV adoption?",
        )
    )

    assert (
        "Electric Vehicles"
        in query
    )

    assert (
        "What is EV adoption?"
        in query
    )


def test_replacement_queries_are_question_specific():

    queries = (
        ResearchService._build_replacement_queries(
            topic="Electric Vehicles",
            questions=[
                "Question 1",
                "Question 2",
            ],
            round_number=2,
        )
    )

    assert len(queries) == 2

    assert queries[0][0] == "Question 1"
    assert queries[1][0] == "Question 2"

    assert (
        "Electric Vehicles"
        in queries[0][1]
    )

    assert (
        "Question 1"
        in queries[0][1]
    )


def test_replacement_queries_change_by_round():

    round_two = (
        ResearchService._build_replacement_queries(
            topic="EV",
            questions=["Question"],
            round_number=2,
        )
    )

    round_three = (
        ResearchService._build_replacement_queries(
            topic="EV",
            questions=["Question"],
            round_number=3,
        )
    )

    assert (
        round_two[0][1]
        != round_three[0][1]
    )


# ============================================================
# UNCOVERED QUESTIONS
# ============================================================


def test_uncovered_questions_returns_questions_without_sources():

    questions = [
        "Question 1",
        "Question 2",
        "Question 3",
    ]

    counts = {
        "Question 1": 1,
        "Question 2": 0,
        "Question 3": 2,
    }

    uncovered = (
        ResearchService._uncovered_questions(
            questions,
            counts,
        )
    )

    assert uncovered == [
        "Question 2"
    ]


def test_uncovered_questions_returns_empty_when_all_covered():

    questions = [
        "Question 1",
        "Question 2",
    ]

    counts = {
        "Question 1": 1,
        "Question 2": 2,
    }

    uncovered = (
        ResearchService._uncovered_questions(
            questions,
            counts,
        )
    )

    assert uncovered == []


# ============================================================
# CANDIDATE PRIORITIZATION
# ============================================================


def test_prioritize_question_coverage_puts_uncovered_first():

    candidate_covered = (
        make_search_result(
            "https://example.com/covered",
            "Question 1",
        )
    )

    candidate_uncovered = (
        make_search_result(
            "https://example.com/uncovered",
            "Question 2",
        )
    )

    candidates = [
        candidate_covered,
        candidate_uncovered,
    ]

    counts = {
        "Question 1": 1,
        "Question 2": 0,
    }

    prioritized = (
        ResearchService._prioritize_question_coverage(
            candidates,
            counts,
        )
    )

    assert (
        prioritized[0].research_question
        == "Question 2"
    )


# ============================================================
# SEARCH DEDUPLICATION
# ============================================================


@patch(
    "services.research_service.search_google"
)
def test_search_queries_deduplicate_urls(
    mock_search,
):

    mock_search.return_value = [
        make_search_result(
            "https://example.com/page",
            "Question 1",
        ),
        make_search_result(
            "https://example.com/page/",
            "Question 1",
        ),
        make_search_result(
            "https://example.org/page",
            "Question 1",
        ),
    ]

    service = make_service()

    bundle = ResearchBundle(
        topic="EV",
        research_questions=[
            "Question 1"
        ],
    )

    candidates = (
        service._search_queries(
            queries=[
                (
                    "Question 1",
                    "EV Question 1",
                )
            ],
            bundle=bundle,
            discovered_urls=set(),
        )
    )

    urls = [
        candidate.url
        for candidate in candidates
    ]

    assert urls == [
        "https://example.com/page",
        "https://example.org/page",
    ]


@patch(
    "services.research_service.search_google"
)
def test_search_queries_skip_already_discovered_urls(
    mock_search,
):

    mock_search.return_value = [
        make_search_result(
            "https://example.com/page",
            "Question 1",
        ),
    ]

    service = make_service()

    bundle = ResearchBundle(
        topic="EV",
        research_questions=[
            "Question 1"
        ],
    )

    discovered_urls = {
        "https://example.com/page"
    }

    candidates = (
        service._search_queries(
            queries=[
                (
                    "Question 1",
                    "EV Question 1",
                )
            ],
            bundle=bundle,
            discovered_urls=discovered_urls,
        )
    )

    assert candidates == []


# ============================================================
# READ CANDIDATES
# ============================================================


@patch(
    "services.research_service.read_url"
)
def test_read_candidates_counts_successful_page(
    mock_read,
):

    mock_read.return_value = (
        make_page(
            "https://example.com/page",
            success=True,
            question="Question 1",
        )
    )

    service = make_service()

    bundle = ResearchBundle(
        topic="EV",
        research_questions=[
            "Question 1"
        ],
        requested_source_count=1,
    )

    result = service._read_candidates(
        candidates=[
            make_search_result(
                "https://example.com/page",
                "Question 1",
            )
        ],
        bundle=bundle,
        attempted_urls=set(),
        question_source_counts={
            "Question 1": 0,
        },
        source_attempts=0,
        target=1,
        require_question_coverage=True,
        emit=Mock(),
    )

    source_attempts, successful_count = result

    assert source_attempts == 1
    assert successful_count == 1
    assert bundle.successful_page_count == 1


@patch(
    "services.research_service.read_url"
)
def test_read_candidates_does_not_count_failed_page(
    mock_read,
):

    mock_read.return_value = (
        make_page(
            "https://example.com/page",
            success=False,
            question="Question 1",
        )
    )

    service = make_service()

    bundle = ResearchBundle(
        topic="EV",
        research_questions=[
            "Question 1"
        ],
        requested_source_count=1,
    )

    result = service._read_candidates(
        candidates=[
            make_search_result(
                "https://example.com/page",
                "Question 1",
            )
        ],
        bundle=bundle,
        attempted_urls=set(),
        question_source_counts={
            "Question 1": 0,
        },
        source_attempts=0,
        target=1,
        require_question_coverage=True,
        emit=Mock(),
    )

    source_attempts, successful_count = result

    assert source_attempts == 1
    assert successful_count == 0
    assert bundle.failed_page_count == 1


@patch(
    "services.research_service.read_url"
)
def test_read_candidates_never_retries_same_url(
    mock_read,
):

    mock_read.return_value = (
        make_page(
            "https://example.com/page",
            success=False,
            question="Question 1",
        )
    )

    service = make_service()

    bundle = ResearchBundle(
        topic="EV",
        research_questions=[
            "Question 1"
        ],
        requested_source_count=2,
    )

    attempted_urls = set()

    candidate = make_search_result(
        "https://example.com/page",
        "Question 1",
    )

    first = service._read_candidates(
        candidates=[candidate],
        bundle=bundle,
        attempted_urls=attempted_urls,
        question_source_counts={
            "Question 1": 0,
        },
        source_attempts=0,
        target=2,
        require_question_coverage=True,
        emit=Mock(),
    )

    second = service._read_candidates(
        candidates=[candidate],
        bundle=bundle,
        attempted_urls=attempted_urls,
        question_source_counts={
            "Question 1": 0,
        },
        source_attempts=first[0],
        target=2,
        require_question_coverage=True,
        emit=Mock(),
    )

    assert first[0] == 1
    assert second[0] == 1

    assert mock_read.call_count == 1


# ============================================================
# ATTEMPT LIMIT
# ============================================================


@patch(
    "services.research_service.read_url"
)
def test_read_candidates_respects_max_source_attempts(
    mock_read,
):

    mock_read.return_value = (
        make_page(
            "https://example.com/page",
            success=True,
            question="Question 1",
        )
    )

    service = make_service()

    bundle = ResearchBundle(
        topic="EV",
        research_questions=[
            "Question 1"
        ],
        requested_source_count=10,
    )

    candidates = [
        make_search_result(
            f"https://example.com/page{i}",
            "Question 1",
        )
        for i in range(10)
    ]

    with patch.object(
        settings,
        "max_source_attempts",
        3,
    ):

        source_attempts, _ = (
            service._read_candidates(
                candidates=candidates,
                bundle=bundle,
                attempted_urls=set(),
                question_source_counts={
                    "Question 1": 0,
                },
                source_attempts=0,
                target=10,
                require_question_coverage=False,
                emit=Mock(),
            )
        )

    assert source_attempts == 3
    assert mock_read.call_count == 3