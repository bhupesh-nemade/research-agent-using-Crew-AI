"""
services/rate_limiter.py

Server-side rate limiting for research pipeline runs.

Two layers, both enforced server-side (never trust the client/UI
alone):

1. Per-identity cooldown — one identity (session or IP) can't start
   a new run until N seconds after its last one.
2. Global daily cap — protects your Serper/OpenRouter budget from
   being exhausted regardless of who's asking.

Backed by SQLite so limits survive a Streamlit process restart and
work correctly even if Streamlit runs multiple worker threads.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

from config import settings

DB_PATH = settings.output_dir / "rate_limit.sqlite3"

# Minimum seconds between two runs from the same identity.
COOLDOWN_SECONDS = 60

# Hard cap on total runs per UTC calendar day, across all users.
DAILY_RUN_CAP = 50

_lock = threading.Lock()


@dataclass
class RateLimitResult:
    allowed: bool
    reason: str = ""
    retry_after_seconds: int = 0


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            identity TEXT NOT NULL,
            started_at REAL NOT NULL,
            day TEXT NOT NULL
        )
        """
    )
    return conn


def _today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def check_and_record(
    identity: str,
    cooldown_seconds: int = COOLDOWN_SECONDS,
    daily_cap: int = DAILY_RUN_CAP,
) -> RateLimitResult:
    """
    Atomically checks whether `identity` is allowed to start a run
    right now, and if so, records the run immediately (so concurrent
    calls can't both slip through).

    `identity` should be something stable per user — a Streamlit
    session id, an authenticated username, or an IP address behind a
    trusted proxy. Never trust a client-supplied identity for the
    daily cap check, since that value is meant to be shared.
    """

    with _lock:
        conn = _connect()
        try:
            now = time.time()
            today = _today_str()

            # --- per-identity cooldown ---
            row = conn.execute(
                """
                SELECT started_at FROM runs
                WHERE identity = ?
                ORDER BY started_at DESC
                LIMIT 1
                """,
                (identity,),
            ).fetchone()

            if row is not None:
                elapsed = now - row[0]
                if elapsed < cooldown_seconds:
                    return RateLimitResult(
                        allowed=False,
                        reason=(
                            "You're going too fast — please wait a "
                            "moment before starting another research run."
                        ),
                        retry_after_seconds=int(cooldown_seconds - elapsed),
                    )

            # --- global daily cap ---
            count_today = conn.execute(
                "SELECT COUNT(*) FROM runs WHERE day = ?",
                (today,),
            ).fetchone()[0]

            if count_today >= daily_cap:
                return RateLimitResult(
                    allowed=False,
                    reason=(
                        "The daily research quota has been reached. "
                        "Please try again tomorrow."
                    ),
                )

            # allowed -> record immediately to close the race window
            conn.execute(
                "INSERT INTO runs (identity, started_at, day) VALUES (?, ?, ?)",
                (identity, now, today),
            )
            conn.commit()

            return RateLimitResult(allowed=True)

        finally:
            conn.close()


def runs_today(identity: Optional[str] = None) -> int:
    """Utility for displaying usage in the UI (e.g. '3/50 runs used today')."""

    conn = _connect()
    try:
        if identity:
            return conn.execute(
                "SELECT COUNT(*) FROM runs WHERE day = ? AND identity = ?",
                (_today_str(), identity),
            ).fetchone()[0]
        return conn.execute(
            "SELECT COUNT(*) FROM runs WHERE day = ?",
            (_today_str(),),
        ).fetchone()[0]
    finally:
        conn.close()