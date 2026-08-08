"""
services/research_service.py

Deterministic research pipeline.

Responsibilities

1. Google Search (Serper)
2. Read webpages
3. Wikipedia
4. arXiv (if scientific)

No LLM calls.

No autonomous tool usage.

No repeated searches.

The output of this service becomes the input for the Verifier Agent.
"""

from __future__ import annotations

from typing import Callable, Optional

from config import settings
from services.logger import pipeline_logger
from services.schemas import ResearchBundle
from tools.arxiv_tool import is_scientific_topic, search_arxiv
from tools.serper_tool import SerperError, search_google
from tools.website_reader import read_url
from tools.wikipedia_tool import get_wikipedia_summary

ProgressCallback = Callable[[str, int], None]


class ResearchService:
    """Collect research from deterministic sources."""

    def run(
        self,
        topic: str,
        on_progress: Optional[ProgressCallback] = None,
    ) -> ResearchBundle:

        def emit(message: str, percent: int):
            if on_progress:
                on_progress(message, percent)

        bundle = ResearchBundle(topic=topic)

        # ======================================================
        # STEP 1 : SERPER SEARCH
        # ======================================================

        emit("🔍 Searching Google", 20)

        with pipeline_logger.track("serper_search"):

            try:

                bundle.search_results = search_google(
                    query=topic,
                    num_results=settings.serper_results_count,
                )

                print("\n")
                print("=" * 100)
                print("GOOGLE SEARCH RESULTS")
                print("=" * 100)

                for result in bundle.search_results:

                    print(f"[{result.rank}] {result.title}")
                    print(result.url)
                    print(result.domain)
                    print("-" * 100)

            except SerperError as exc:

                print(exc)

                bundle.search_results = []

        # ======================================================
        # STEP 2 : WEBSITE READER
        # ======================================================

        emit("🌐 Reading Websites", 40)

        for result in bundle.search_results:

            emit(
                f"🌐 Reading {result.domain}",
                40,
            )

            with pipeline_logger.track(
                f"read_page:{result.url}"
            ):

                page = read_url(result.url)

                # Keep BOTH successful and failed pages. Failed pages
                # are not citable evidence (they carry no content) but
                # they must still show up in the report's Appendix,
                # which lists every webpage the Research Service
                # attempted, per report requirements.
                bundle.pages.append(page)

                if not page.success:

                    print(
                        f"Skipped (not citable) : {result.url}"
                    )

        successful_count = sum(1 for p in bundle.pages if p.success)
        print("\n")
        print("=" * 100)
        print(f"Successful Pages : {successful_count} / {len(bundle.pages)} attempted")
        print("=" * 100)

        # ======================================================
        # STEP 3 : WIKIPEDIA
        # ======================================================

        if _wikipedia_is_useful(topic):

            emit("📚 Searching Wikipedia", 60)

            with pipeline_logger.track(
                "wikipedia_search"
            ):

                bundle.wikipedia = get_wikipedia_summary(
                    topic
                )

        # ======================================================
        # STEP 4 : ARXIV
        # ======================================================

        if is_scientific_topic(topic):

            emit("📖 Reading Academic Papers", 75)

            with pipeline_logger.track(
                "arxiv_search"
            ):

                bundle.arxiv_papers = search_arxiv(
                    topic
                )

        print("\n")
        print("=" * 100)
        print("RESEARCH COLLECTION COMPLETE")
        print("=" * 100)
        print(f"Google Results : {len(bundle.search_results)}")
        print(f"Pages Read     : {successful_count} / {len(bundle.pages)} attempted")
        print(
            f"Wikipedia      : {'Yes' if bundle.wikipedia else 'No'}"
        )
        print(f"arXiv Papers   : {len(bundle.arxiv_papers)}")
        print("=" * 100)

        return bundle


def _wikipedia_is_useful(topic: str) -> bool:
    """
    Wikipedia provides inexpensive background context.

    Always enabled.
    """

    return True