"""
config.py

Centralized configuration for the AI Research Agent.

All configuration is loaded from the .env file.
Changing the model only requires editing OPENROUTER_MODEL in .env.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

OUTPUT_DIR = BASE_DIR / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)

LOG_FILE = OUTPUT_DIR / "logs.jsonl"


class Settings(BaseModel):
    # =====================================================
    # OpenRouter Configuration
    # =====================================================

    openrouter_api_key: str = Field(
        default_factory=lambda: os.getenv("OPENROUTER_API_KEY", "")
    )

    openrouter_base_url: str = Field(
        default_factory=lambda: os.getenv(
            "OPENROUTER_BASE_URL",
            "https://openrouter.ai/api/v1",
        )
    )

    # IMPORTANT:
    # Model is ALWAYS read from .env.
    # Never hardcode a model here.
    openrouter_model: str = Field(
        default_factory=lambda: os.getenv("OPENROUTER_MODEL", "")
    )

    llm_temperature: float = Field(
        default_factory=lambda: float(
            os.getenv("LLM_TEMPERATURE", "0.3")
        )
    )

    llm_max_tokens: int = Field(
        default_factory=lambda: int(
            os.getenv("LLM_MAX_TOKENS", "2000")
        )
    )

    llm_top_p: float = Field(
        default_factory=lambda: float(
            os.getenv("LLM_TOP_P", "1.0")
        )
    )

    llm_timeout: int = Field(
        default_factory=lambda: int(
            os.getenv("LLM_TIMEOUT", "120")
        )
    )

    # =====================================================
    # Serper
    # =====================================================

    serper_api_key: str = Field(
        default_factory=lambda: os.getenv("SERPER_API_KEY", "")
    )

    serper_results_count: int = Field(
        default_factory=lambda: int(
            os.getenv("SERPER_RESULTS_COUNT", "8")
        )
    )

    serper_max_retries: int = Field(
        default_factory=lambda: int(
            os.getenv("SERPER_MAX_RETRIES", "2")
        )
    )

    # =====================================================
    # Website Reader
    # =====================================================

    request_timeout_seconds: int = Field(
        default_factory=lambda: int(
            os.getenv("REQUEST_TIMEOUT_SECONDS", "10")
        )
    )

    website_read_max_chars: int = Field(
        default_factory=lambda: int(
            os.getenv("WEBSITE_READ_MAX_CHARS", "6000")
        )
    )

    # =====================================================
    # Output
    # =====================================================

    output_dir: Path = OUTPUT_DIR
    log_file: Path = LOG_FILE

    class Config:
        arbitrary_types_allowed = True


settings = Settings()


def validate_settings() -> None:
    if not settings.openrouter_api_key:
        raise ValueError(
            "OPENROUTER_API_KEY is missing in .env"
        )

    if not settings.serper_api_key:
        raise ValueError(
            "SERPER_API_KEY is missing in .env"
        )

    if not settings.openrouter_model:
        raise ValueError(
            "OPENROUTER_MODEL is missing in .env"
        )


def get_llm(temperature: float | None = None):
    """
    Creates and returns the CrewAI LLM.
    """

    from crewai import LLM

    validate_settings()

    print("=" * 80)
    print("LLM CONFIGURATION")
    print(f"Model       : {repr(settings.openrouter_model)}")
    print(f"Base URL    : {settings.openrouter_base_url}")
    print(f"Temperature : {settings.llm_temperature}")
    print(f"Max Tokens  : {settings.llm_max_tokens}")
    print("=" * 80)

    return LLM(
        model=settings.openrouter_model,
        base_url=settings.openrouter_base_url,
        api_key=settings.openrouter_api_key,
        temperature=temperature
        if temperature is not None
        else settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
        top_p=settings.llm_top_p,
        timeout=settings.llm_timeout,
    )