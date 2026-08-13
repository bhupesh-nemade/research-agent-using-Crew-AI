"""
services/research_service.py

Deterministic source collection layer.

Responsibilities:

1. Receive questions from Planner.
2. Search every question independently.
3. Ensure every question receives at least one usable source.
4. Fill the remaining requested source budget.
5. Retry temporary webpage failures.
6. Search for replacement sources when sources fail.
7. Avoid duplicate URLs.
8. Track source collection status.
9. Collect Wikipedia/arXiv supplemental information.

This service does NOT use an LLM.

Production guarantees:

- Failed webpages never count as successful sources.
- Duplicate URLs are never retried.
- Uncovered questions are prioritized during replacement search.
- A failed replacement search does not terminate the whole loop.
- The service continues searching until the target is reached
  or the configured safety limits are exhausted.
- All operational logs can be correlated to one research run.
"""

from __future__ import annotations

from typing import Callable, Optional
from urllib.parse import urlsplit, urlunsplit

from config import settings

from services.logger import pipeline_logger

from services.schemas import (
    ResearchBundle,
    SearchResult,
)

from tools.arxiv_tool import (
    is_scientific_topic,
    search_arxiv,
)

from tools.serper_tool import (
    SerperError,
    search_google,
)

from tools.website_reader import (
    read_url,
)

from tools.wikipedia_tool import (
    get_wikipedia_summary,
)


ProgressCallback = Callable[
    [str, int],
    None,
]



class ResearchService:

    # ==========================================================
    # MAIN RESEARCH SERVICE
    # ==========================================================

    def run(
        self,
        topic: str,
        research_questions: list[str],
        on_progress: Optional[
            ProgressCallback
        ] = None,
        run_id: Optional[str] = None,
    ) -> ResearchBundle:

        def emit(
            message: str,
            percent: int,
        ) -> None:

            if on_progress:

                on_progress(
                    message,
                    percent,
                )

        # ======================================================
        # CLEAN QUESTIONS
        # ======================================================

        questions = self._clean_questions(
            research_questions
        )

        if not questions:

            raise ValueError(
                "ResearchService requires at least one research question."
            )

        target = settings.target_source_count

        bundle = ResearchBundle(
            topic=topic,
            research_questions=questions,
            requested_source_count=target,
        )

        # ======================================================
        # STATE
        # ======================================================

        # URL -> already attempted
        attempted_urls: set[str] = set()

        # URL -> already discovered from Serper
        discovered_urls: set[str] = set()

        # Question -> successful source count
        question_source_counts = {
            question: 0
            for question in questions
        }

        source_attempts = 0
        search_rounds = 0

        # ======================================================
        # PHASE 1
        # Ensure every Planner question has at least one
        # usable source.
        # ======================================================

        emit(
            "🔍 Searching each research question",
            20,
        )

        search_rounds += 1

        initial_queries = [
            (
                question,
                self._build_initial_query(
                    topic,
                    question,
                ),
            )
            for question in questions
        ]

        candidates = self._search_queries(
            queries=initial_queries,
            bundle=bundle,
            discovered_urls=discovered_urls,
            run_id=run_id,
        )

        prioritized_candidates = (
            self._prioritize_question_coverage(
                candidates,
                question_source_counts,
            )
        )

        (
            source_attempts,
            _,
        ) = self._read_candidates(
            candidates=prioritized_candidates,
            bundle=bundle,
            attempted_urls=attempted_urls,
            question_source_counts=question_source_counts,
            source_attempts=source_attempts,
            target=target,
            require_question_coverage=True,
            emit=emit,
            run_id=run_id,
        )

        # ======================================================
        # PHASE 2
        # Fill remaining source budget using unused candidates
        # from the initial searches.
        # ======================================================

        successful_count = (
            bundle.successful_page_count
        )

        if (
            successful_count < target
            and source_attempts
            < settings.max_source_attempts
        ):

            emit(
                (
                    f"📚 Filling source budget: "
                    f"{successful_count}/{target}"
                ),
                45,
            )

            remaining_candidates = [
                candidate
                for candidate in candidates
                if self._normalize_url(
                    candidate.url
                ) not in attempted_urls
            ]

            (
                source_attempts,
                successful_count,
            ) = self._read_candidates(
                candidates=remaining_candidates,
                bundle=bundle,
                attempted_urls=attempted_urls,
                question_source_counts=question_source_counts,
                source_attempts=source_attempts,
                target=target,
                require_question_coverage=False,
                emit=emit,
                run_id=run_id,
            )

        # ======================================================
        # PHASE 3
        # ADAPTIVE REPLACEMENT SEARCH
        #
        # Important:
        #
        # We DO NOT break just because one replacement search
        # returned zero candidates.
        #
        # We generate another query variant and continue.
        # ======================================================

        replacement_stagnation = 0

        while (
            (
                bundle.successful_page_count < target
                or self._uncovered_questions(
                    questions,
                    question_source_counts,
                )
            )
            and search_rounds
            < settings.max_search_rounds
            and source_attempts
            < settings.max_source_attempts
        ):

            search_rounds += 1

            uncovered = (
                self._uncovered_questions(
                    questions,
                    question_source_counts,
                )
            )

            missing_sources = max(
                0,
                target
                - bundle.successful_page_count,
            )

            emit(
                (
                    f"🔄 Replacement search round "
                    f"{search_rounds}/"
                    f"{settings.max_search_rounds} | "
                    f"{bundle.successful_page_count}/"
                    f"{target} usable sources | "
                    f"{len(uncovered)} uncovered questions"
                ),
                min(
                    80,
                    48 + search_rounds * 7,
                ),
            )

            replacement_questions = (
                uncovered
                if uncovered
                else questions
            )

            replacement_queries = (
                self._build_replacement_queries(
                    topic=topic,
                    questions=replacement_questions,
                    round_number=search_rounds,
                )
            )

            replacement_candidates = (
                self._search_queries(
                    queries=replacement_queries,
                    bundle=bundle,
                    discovered_urls=discovered_urls,
                    run_id=run_id,
                )
            )

            # ==================================================
            # Do not stop the replacement phase just because
            # this particular search returned zero candidates.
            # ==================================================

            if not replacement_candidates:

                replacement_stagnation += 1

                print(
                    (
                        "⚠ Replacement search produced "
                        f"no new candidates "
                        f"(stagnation={replacement_stagnation})."
                    )
                )

                continue

            replacement_stagnation = 0

            prioritized_candidates = (
                self._prioritize_question_coverage(
                    replacement_candidates,
                    question_source_counts,
                )
            )

            (
                source_attempts,
                _,
            ) = self._read_candidates(
                candidates=prioritized_candidates,
                bundle=bundle,
                attempted_urls=attempted_urls,
                question_source_counts=question_source_counts,
                source_attempts=source_attempts,
                target=target,
                require_question_coverage=bool(
                    uncovered
                ),
                emit=emit,
                run_id=run_id,
            )

            if (
                bundle.successful_page_count
                >= target
                and not self._uncovered_questions(
                    questions,
                    question_source_counts,
                )
            ):

                break

        # ======================================================
        # FINAL COLLECTION STATE
        # ======================================================

        uncovered_questions = (
            self._uncovered_questions(
                questions,
                question_source_counts,
            )
        )

        successful_count = (
            bundle.successful_page_count
        )

        covered_question_count = (
            len(questions)
            - len(uncovered_questions)
        )

        if (
            successful_count >= target
            and not uncovered_questions
        ):

            collection_status = "COMPLETED"

        elif successful_count > 0:

            collection_status = "PARTIAL"

        else:

            collection_status = "FAILED"

        bundle.collection_status = (
            collection_status
        )

        bundle.search_rounds = (
            search_rounds
        )

        bundle.source_attempts = (
            source_attempts
        )

        bundle.covered_question_count = (
            covered_question_count
        )

        bundle.uncovered_questions = (
            uncovered_questions
        )

        # ======================================================
        # WIKIPEDIA
        # ======================================================

        emit(
            "📚 Searching Wikipedia",
            82,
        )

        try:

            with pipeline_logger.track(
                "wikipedia_search",
                run_id=run_id,
                metadata={
                    "topic": topic,
                },
            ):

                bundle.wikipedia = (
                    get_wikipedia_summary(
                        topic
                    )
                )

        except Exception as exc:

            print(
                f"Wikipedia search failed: {exc}"
            )

        # ======================================================
        # arXiv
        # ======================================================

        if is_scientific_topic(topic):

            emit(
                "📖 Searching arXiv",
                86,
            )

            try:

                with pipeline_logger.track(
                    "arxiv_search",
                    run_id=run_id,
                    metadata={
                        "topic": topic,
                    },
                ):

                    bundle.arxiv_papers = (
                        search_arxiv(
                            topic
                        )
                    )

            except Exception as exc:

                print(
                    f"arXiv search failed: {exc}"
                )

        # ======================================================
        # FINAL SUMMARY
        # ======================================================

        emit(
            (
                f"📚 Source collection: "
                f"{successful_count}/"
                f"{target} usable sources | "
                f"{covered_question_count}/"
                f"{len(questions)} questions covered"
            ),
            88,
        )

        print("=" * 100)
        print("RESEARCH COLLECTION SUMMARY")
        print("=" * 100)

        print(
            f"Requested sources : {target}"
        )

        print(
            f"Successful sources: "
            f"{successful_count}"
        )

        print(
            f"Failed attempts   : "
            f"{bundle.failed_page_count}"
        )

        print(
            f"Questions covered : "
            f"{covered_question_count}/"
            f"{len(questions)}"
        )

        print(
            f"Search rounds     : "
            f"{search_rounds}"
        )

        print(
            f"Source attempts   : "
            f"{source_attempts}"
        )

        print(
            f"Status            : "
            f"{collection_status}"
        )

        if uncovered_questions:

            print(
                "Uncovered questions:"
            )

            for question in (
                uncovered_questions
            ):

                print(
                    f"  - {question}"
                )

        print("=" * 100)

        return bundle

    # ==========================================================
    # SEARCH
    # ==========================================================

    def _search_queries(
        self,
        queries: list[tuple[str, str]],
        bundle: ResearchBundle,
        discovered_urls: set[str],
        run_id: Optional[str] = None,
    ) -> list[SearchResult]:

        candidates: list[SearchResult] = []

        for (
            research_question,
            query,
        ) in queries:

            query = query.strip()

            if not query:
                continue

            print("=" * 100)

            print(
                "RESEARCH QUESTION"
            )

            print(
                research_question
            )

            print(
                "SEARCH QUERY"
            )

            print(
                query
            )

            print("=" * 100)

            try:

                with pipeline_logger.track(
                    f"serper_search:{query}",
                    run_id=run_id,
                    metadata={
                        "research_question": (
                            research_question
                        ),
                        "query": query,
                    },
                ):

                    results = search_google(
                        query=query,
                        num_results=(
                            settings.serper_results_per_query
                        ),
                        research_question=(
                            research_question
                        ),
                    )

            except SerperError as exc:

                print(
                    "Search failed:"
                )

                print(
                    exc
                )

                continue

            for result in results:

                normalized_url = (
                    self._normalize_url(
                        result.url
                    )
                )

                if not normalized_url:
                    continue

                if (
                    normalized_url
                    in discovered_urls
                ):
                    continue

                discovered_urls.add(
                    normalized_url
                )

                result.url = (
                    normalized_url
                )

                candidates.append(
                    result
                )

                bundle.search_results.append(
                    result
                )

        return candidates

    # ==========================================================
    # READ CANDIDATES
    # ==========================================================

    def _read_candidates(
        self,
        candidates: list[SearchResult],
        bundle: ResearchBundle,
        attempted_urls: set[str],
        question_source_counts: dict[str, int],
        source_attempts: int,
        target: int,
        require_question_coverage: bool,
        emit: ProgressCallback,
        run_id: Optional[str] = None,
    ) -> tuple[int, int]:

        for result in candidates:

            # --------------------------------------------------
            # Stop filling once target has been reached.
            #
            # During question-coverage mode we continue until
            # all questions have at least one source.
            # --------------------------------------------------

            if (
                bundle.successful_page_count
                >= target
                and not require_question_coverage
            ):

                break

            # --------------------------------------------------
            # Global source-attempt safety limit.
            # --------------------------------------------------

            if (
                source_attempts
                >= settings.max_source_attempts
            ):

                break

            normalized_url = (
                self._normalize_url(
                    result.url
                )
            )

            if not normalized_url:
                continue

            if normalized_url in attempted_urls:
                continue

            # --------------------------------------------------
            # During question coverage, skip a question that
            # already has a usable source.
            # --------------------------------------------------

            if (
                require_question_coverage
                and question_source_counts.get(
                    result.research_question,
                    0,
                ) >= 1
            ):

                continue

            attempted_urls.add(
                normalized_url
            )

            source_attempts += 1

            emit(
                (
                    f"🌐 Reading source "
                    f"{source_attempts}/"
                    f"{settings.max_source_attempts}: "
                    f"{result.domain}"
                ),
                min(
                    80,
                    25 + source_attempts * 2,
                ),
            )

            try:

                with pipeline_logger.track(
                    f"read_page:{normalized_url}",
                    run_id=run_id,
                    metadata={
                        "research_question": (
                            result.research_question
                        ),
                        "url": normalized_url,
                        "domain": result.domain,
                    },
                ):

                    page = read_url(
                        url=normalized_url,
                        research_question=(
                            result.research_question
                        ),
                        search_query=(
                            result.search_query
                        ),
                    )

            except Exception as exc:

                print(
                    f"✗ Unexpected source error: "
                    f"{normalized_url}"
                )

                print(
                    exc
                )

                continue

            bundle.pages.append(
                page
            )

            if page.success:

                question = (
                    result.research_question
                )

                question_source_counts[
                    question
                ] = (
                    question_source_counts.get(
                        question,
                        0,
                    )
                    + 1
                )

                print(
                    f"✓ Usable source "
                    f"{bundle.successful_page_count}/"
                    f"{target}: "
                    f"{normalized_url}"
                )

            else:

                print(
                    f"✗ Failed source: "
                    f"{normalized_url}"
                )

                print(
                    f"  Reason: "
                    f"{page.error}"
                )

        return (
            source_attempts,
            bundle.successful_page_count,
        )

    # ==========================================================
    # QUESTION PRIORITIZATION
    # ==========================================================

    @staticmethod
    def _prioritize_question_coverage(
        candidates: list[SearchResult],
        question_source_counts: dict[str, int],
    ) -> list[SearchResult]:

        uncovered = {
            question
            for question, count
            in question_source_counts.items()
            if count == 0
        }

        coverage_candidates = [
            candidate
            for candidate in candidates
            if candidate.research_question
            in uncovered
        ]

        remaining = [
            candidate
            for candidate in candidates
            if candidate
            not in coverage_candidates
        ]

        return (
            coverage_candidates
            + remaining
        )

    # ==========================================================
    # UNCOVERED QUESTIONS
    # ==========================================================

    @staticmethod
    def _uncovered_questions(
        questions: list[str],
        question_source_counts: dict[str, int],
    ) -> list[str]:

        return [
            question
            for question in questions
            if question_source_counts.get(
                question,
                0,
            ) == 0
        ]

    # ==========================================================
    # QUERY GENERATION
    # ==========================================================

    @staticmethod
    def _build_initial_query(
        topic: str,
        question: str,
    ) -> str:

        return (
            f"{topic} {question}"
        ).strip()

    @staticmethod
    def _build_replacement_queries(
        topic: str,
        questions: list[str],
        round_number: int,
    ) -> list[tuple[str, str]]:

        # ------------------------------------------------------
        # Each round uses a substantially different query
        # intent.
        # ------------------------------------------------------

        variants = {
            2: [
                "research study",
                "peer reviewed study",
                "industry report",
                "evidence",
                "analysis",
            ],

            3: [
                "official report",
                "government report",
                "academic research",
                "systematic review",
                "statistics",
            ],

            4: [
                "2025 report",
                "2026 report",
                "case study",
                "real world evidence",
                "implementation study",
            ],

            5: [
                "site:gov",
                "site:edu",
                "site:org",
                "site:who.int",
                "site:oecd.org",
            ],

            6: [
                "study findings",
                "measured outcomes",
                "clinical evidence",
                "economic analysis",
                "policy analysis",
            ],
        }

        suffixes = variants.get(
            round_number,
            [
                "evidence",
                "research",
                "analysis",
                "report",
                "study",
            ],
        )

        queries: list[
            tuple[str, str]
        ] = []

        for index, question in enumerate(
            questions
        ):

            suffix = suffixes[
                index % len(suffixes)
            ]

            query = (
                f"{topic} "
                f"{question} "
                f"{suffix}"
            ).strip()

            queries.append(
                (
                    question,
                    query,
                )
            )

        return queries

    # ==========================================================
    # QUESTION CLEANING
    # ==========================================================

    @staticmethod
    def _clean_questions(
        questions: list[str],
    ) -> list[str]:

        cleaned: list[str] = []

        seen: set[str] = set()

        for question in questions:

            if not question:
                continue

            value = " ".join(
                question.split()
            ).strip()

            if not value:
                continue

            key = value.lower()

            if key in seen:
                continue

            seen.add(
                key
            )

            cleaned.append(
                value
            )

        return cleaned

    # ==========================================================
    # URL NORMALIZATION
    # ==========================================================

    @staticmethod
    def _normalize_url(
        url: str,
    ) -> str:

        try:

            parsed = urlsplit(
                url.strip()
            )

            if parsed.scheme.lower() not in {
                "http",
                "https",
            }:

                return ""

            if not parsed.netloc:

                return ""

            scheme = (
                parsed.scheme.lower()
            )

            netloc = (
                parsed.netloc.lower()
            )

            path = (
                parsed.path.rstrip("/")
                or "/"
            )

            # Remove fragment.
            fragment = ""

            return urlunsplit(
                (
                    scheme,
                    netloc,
                    path,
                    parsed.query,
                    fragment,
                )
            )

        except Exception:

            return ""