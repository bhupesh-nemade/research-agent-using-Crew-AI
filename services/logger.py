"""
services/logger.py

Structured JSONL logging for the research pipeline.

Each log entry contains:

- timestamp
- run_id
- stage
- execution_time_seconds
- status
- error
- metadata

The logger is dependency-free and uses only the Python standard library.

No LLM calls are made here.
"""

from __future__ import annotations

import json
import logging
import os
import time
import uuid

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

import requests

from config import settings


# ============================================================
# OPTIONAL ERROR MONITORING (Sentry)
# ============================================================

_SENTRY_DSN = os.getenv("SENTRY_DSN", "")

if _SENTRY_DSN:
    try:
        import sentry_sdk

        sentry_sdk.init(dsn=_SENTRY_DSN, traces_sample_rate=0.0)
    except ImportError:
        print(
            "⚠ SENTRY_DSN is set but 'sentry-sdk' is not installed. "
            "Run: pip install sentry-sdk"
        )


def _alert_slack(stage: str, run_id: Optional[str], error: str) -> None:
    """
    Fire-and-forget Slack notification for pipeline failures.

    Never allowed to raise or block the pipeline: alerting failures
    are printed, not propagated.
    """

    webhook_url = os.getenv("SLACK_WEBHOOK_URL", "")
    if not webhook_url:
        return

    try:
        requests.post(
            webhook_url,
            json={
                "text": (
                    f":rotating_light: *Research pipeline failure*\n"
                    f"*Stage:* {stage}\n"
                    f"*Run ID:* {run_id or 'n/a'}\n"
                    f"*Error:* {error[:500]}"
                )
            },
            timeout=5,
        )
    except Exception as exc:
        print(f"⚠ Slack alert failed to send: {exc}")


# ============================================================
# CREWAI LOGGING FILTER
# ============================================================


class CrewAINoiseFilter(logging.Filter):
    """
    Suppress only the specific CrewAI internal log messages that
    are currently known to be noisy during otherwise successful
    LLM executions.

    Important:
    This does NOT suppress all CrewAI errors.
    """

    _SUPPRESSED_MESSAGES = (
        "OpenAI API call failed: 'NoneType' object is not iterable",
        "Error executing listener call_llm_and_parse: 'NoneType' object is not iterable",
        "[CrewAIEventsBus] Warning: Event pairing mismatch.",
    )

    def filter(
        self,
        record: logging.LogRecord,
    ) -> bool:

        message = record.getMessage()

        return not any(
            pattern in message
            for pattern in self._SUPPRESSED_MESSAGES
        )


def install_crewai_log_filter() -> None:
    """
    Install the CrewAI noise filter on logging handlers.

    Handler-level filtering is used because child logger records
    propagate through handlers.
    """

    noise_filter = CrewAINoiseFilter()

    root_logger = logging.getLogger()

    # --------------------------------------------------------
    # Existing handlers
    # --------------------------------------------------------

    for handler in root_logger.handlers:

        handler.addFilter(
            noise_filter
        )

    # --------------------------------------------------------
    # Future handlers added to root can be handled by the
    # application's logging configuration if needed.
    # --------------------------------------------------------

    # Specific CrewAI loggers receive the filter as well.
    for logger_name in (
        "crewai",
        "crewai.flow.runtime",
        "crewai.events",
        "crewai.llms",
    ):

        logger = logging.getLogger(
            logger_name
        )

        logger.addFilter(
            noise_filter
        )


# Install before pipeline execution.
install_crewai_log_filter()


# ============================================================
# PIPELINE LOGGER
# ============================================================


class PipelineLogger:

    def __init__(
        self,
        log_file: Path = settings.log_file,
    ) -> None:

        self.log_file = log_file

        self.log_file.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

    # ========================================================
    # RUN ID
    # ========================================================

    @staticmethod
    def create_run_id() -> str:
        """
        Create a unique identifier for one complete research run.
        """

        return uuid.uuid4().hex

    # ========================================================
    # WRITE
    # ========================================================

    def write(
        self,
        stage: str,
        execution_time: float,
        status: str,
        run_id: Optional[str] = None,
        error: Optional[str] = None,
        metadata: Optional[
            dict[str, Any]
        ] = None,
    ) -> None:
        """
        Write one structured JSONL event.

        Logging failures must never terminate the research run.
        """

        entry = {
            "timestamp": (
                datetime
                .now(timezone.utc)
                .isoformat()
            ),
            "run_id": run_id,
            "stage": stage,
            "execution_time_seconds": round(
                execution_time,
                3,
            ),
            "status": status,
            "error": error,
            "metadata": metadata or {},
        }

        try:

            with self.log_file.open(
                "a",
                encoding="utf-8",
            ) as file:

                file.write(
                    json.dumps(
                        entry,
                        ensure_ascii=False,
                    )
                    + "\n"
                )

        except Exception as exc:
            """
            Operational logging must never crash the pipeline.
            """

            print(
                f"⚠ Pipeline logging failed: {exc}"
            )

        if status == "error":
            # Alerting happens after the log write attempt, and is
            # itself never allowed to affect pipeline execution.
            try:
                if _SENTRY_DSN:
                    import sentry_sdk

                    sentry_sdk.capture_message(
                        f"Pipeline stage '{stage}' failed: {error}",
                        level="error",
                    )
            except Exception as exc:
                print(f"⚠ Sentry capture failed: {exc}")

            _alert_slack(stage, run_id, error or "unknown error")

    # ========================================================
    # TRACK
    # ========================================================

    @contextmanager
    def track(
        self,
        stage: str,
        run_id: Optional[str] = None,
        metadata: Optional[
            dict[str, Any]
        ] = None,
    ) -> Iterator[None]:
        """
        Context manager that automatically records:

        - execution duration
        - success/error
        - run correlation ID
        - metadata
        """

        start = time.perf_counter()

        try:

            yield

        except Exception as exc:

            self.write(
                stage=stage,
                execution_time=(
                    time.perf_counter()
                    - start
                ),
                status="error",
                run_id=run_id,
                error=str(exc),
                metadata=metadata,
            )

            raise

        else:

            self.write(
                stage=stage,
                execution_time=(
                    time.perf_counter()
                    - start
                ),
                status="success",
                run_id=run_id,
                metadata=metadata,
            )


# ============================================================
# GLOBAL LOGGER
# ============================================================

pipeline_logger = PipelineLogger()