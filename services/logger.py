"""
services/logger.py

Structured JSONL logging for every pipeline stage. One line per event,
written as: {timestamp, stage, execution_time, status, error}.

Kept dependency-free (stdlib `json` + `time`) since this is purely
operational logging, not something an LLM ever touches.
"""

from __future__ import annotations

import json
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

from config import settings


class PipelineLogger:
    def __init__(self, log_file: Path = settings.log_file):
        self.log_file = log_file
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

    def write(
        self,
        stage: str,
        execution_time: float,
        status: str,
        error: Optional[str] = None,
    ) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "stage": stage,
            "execution_time_seconds": round(execution_time, 3),
            "status": status,
            "error": error,
        }
        with self.log_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    @contextmanager
    def track(self, stage: str) -> Iterator[None]:
        """Context manager: logs success/failure and timing automatically."""
        start = time.perf_counter()
        try:
            yield
        except Exception as exc:  # noqa: BLE001 - we log then re-raise
            self.write(stage, time.perf_counter() - start, status="error", error=str(exc))
            raise
        else:
            self.write(stage, time.perf_counter() - start, status="success")


pipeline_logger = PipelineLogger()
