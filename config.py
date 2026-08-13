"""
config.py

Centralized application configuration.

All environment-driven settings for:

- OpenRouter / CrewAI LLM
- Serper
- Website reader
- Research source collection
- Retry / resilience behavior
- Output files

are defined here.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator


# ============================================================
# ENVIRONMENT
# ============================================================

load_dotenv()


# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

OUTPUT_DIR = BASE_DIR / "outputs"
OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

LOG_FILE = OUTPUT_DIR / "logs.jsonl"


# ============================================================
# SETTINGS
# ============================================================

class Settings(BaseModel):

    # ========================================================
    # OpenRouter Configuration
    # ========================================================

    openrouter_api_key: str = Field(
        default_factory=lambda: os.getenv(
            "OPENROUTER_API_KEY",
            "",
        )
    )

    openrouter_base_url: str = Field(
        default_factory=lambda: os.getenv(
            "OPENROUTER_BASE_URL",
            "https://openrouter.ai/api/v1",
        )
    )

    openrouter_model: str = Field(
        default_factory=lambda: os.getenv(
            "OPENROUTER_MODEL",
            "",
        )
    )

    # Comma-separated list of fallback models, tried in order by
    # OpenRouter itself if the primary model errors or is rate
    # limited. See https://openrouter.ai/docs/features/model-routing
    # Leave empty to disable fallback routing.
    openrouter_fallback_models: list[str] = Field(
        default_factory=lambda: [
            m.strip()
            for m in os.getenv("OPENROUTER_FALLBACK_MODELS", "").split(",")
            if m.strip()
        ]
    )

    llm_temperature: float = Field(
        default_factory=lambda: float(
            os.getenv(
                "LLM_TEMPERATURE",
                "0.3",
            )
        )
    )

    llm_max_tokens: int = Field(
        default_factory=lambda: int(
            os.getenv(
                "LLM_MAX_TOKENS",
                "2000",
            )
        )
    )

    llm_top_p: float = Field(
        default_factory=lambda: float(
            os.getenv(
                "LLM_TOP_P",
                "1.0",
            )
        )
    )

    llm_timeout: int = Field(
        default_factory=lambda: int(
            os.getenv(
                "LLM_TIMEOUT",
                "120",
            )
        )
    )

    # ========================================================
    # LLM Reliability
    # ========================================================

    # Number of attempts for Researcher / Verifier / Writer
    # LLM calls.
    llm_max_retries: int = Field(
        default_factory=lambda: int(
            os.getenv(
                "LLM_MAX_RETRIES",
                "3",
            )
        )
    )

    # Base delay used by exponential backoff.
    #
    # Example:
    #
    # attempt 1 fails -> 2 sec
    # attempt 2 fails -> 4 sec
    # attempt 3 fails -> stop
    #
    llm_retry_delay_seconds: float = Field(
        default_factory=lambda: float(
            os.getenv(
                "LLM_RETRY_DELAY_SECONDS",
                "2",
            )
        )
    )

    # ========================================================
    # Serper
    # ========================================================

    serper_api_key: str = Field(
        default_factory=lambda: os.getenv(
            "SERPER_API_KEY",
            "",
        )
    )

    # Target number of successfully readable web sources.
    target_source_count: int = Field(
        default_factory=lambda: int(
            os.getenv(
                "TARGET_SOURCE_COUNT",
                "8",
            )
        )
    )

    # Number of candidates requested from Serper
    # for each research question.
    serper_results_per_query: int = Field(
        default_factory=lambda: int(
            os.getenv(
                "SERPER_RESULTS_PER_QUERY",
                "4",
            )
        )
    )

    # Number of retries for a failed Serper request.
    serper_max_retries: int = Field(
        default_factory=lambda: int(
            os.getenv(
                "SERPER_MAX_RETRIES",
                "2",
            )
        )
    )

    # Maximum number of replacement-search rounds.
    max_search_rounds: int = Field(
        default_factory=lambda: int(
            os.getenv(
                "MAX_SEARCH_ROUNDS",
                "3",
            )
        )
    )

    # Maximum number of different URLs that may be attempted
    # during one research run.
    max_source_attempts: int = Field(
        default_factory=lambda: int(
            os.getenv(
                "MAX_SOURCE_ATTEMPTS",
                "30",
            )
        )
    )

    # Maximum retry attempts for one webpage.
    website_max_retries: int = Field(
        default_factory=lambda: int(
            os.getenv(
                "WEBSITE_MAX_RETRIES",
                "1",
            )
        )
    )

    # ========================================================
    # Website Reader
    # ========================================================

    request_timeout_seconds: int = Field(
        default_factory=lambda: int(
            os.getenv(
                "REQUEST_TIMEOUT_SECONDS",
                "10",
            )
        )
    )

    website_read_max_chars: int = Field(
        default_factory=lambda: int(
            os.getenv(
                "WEBSITE_READ_MAX_CHARS",
                "6000",
            )
        )
    )

    # ========================================================
    # Output
    # ========================================================

    output_dir: Path = OUTPUT_DIR

    # Required by services.logger.PipelineLogger.
    log_file: Path = LOG_FILE

    # Pydantic model configuration.
    model_config = {
        "arbitrary_types_allowed": True,
    }

    # ========================================================
    # Validators
    # ========================================================

    @field_validator(
        "llm_temperature"
    )
    @classmethod
    def validate_temperature(
        cls,
        value: float,
    ) -> float:

        if not 0 <= value <= 2:

            raise ValueError(
                "LLM_TEMPERATURE must be between 0 and 2."
            )

        return value

    @field_validator(
        "llm_max_tokens"
    )
    @classmethod
    def validate_max_tokens(
        cls,
        value: int,
    ) -> int:

        if value <= 0:

            raise ValueError(
                "LLM_MAX_TOKENS must be greater than 0."
            )

        return value

    @field_validator(
        "llm_timeout"
    )
    @classmethod
    def validate_llm_timeout(
        cls,
        value: int,
    ) -> int:

        if value <= 0:

            raise ValueError(
                "LLM_TIMEOUT must be greater than 0."
            )

        return value

    @field_validator(
        "llm_max_retries"
    )
    @classmethod
    def validate_llm_max_retries(
        cls,
        value: int,
    ) -> int:

        if value < 0:

            raise ValueError(
                "LLM_MAX_RETRIES cannot be negative."
            )

        return value

    @field_validator(
        "llm_retry_delay_seconds"
    )
    @classmethod
    def validate_llm_retry_delay(
        cls,
        value: float,
    ) -> float:

        if value < 0:

            raise ValueError(
                "LLM_RETRY_DELAY_SECONDS cannot be negative."
            )

        return value

    @field_validator(
        "target_source_count"
    )
    @classmethod
    def validate_target_source_count(
        cls,
        value: int,
    ) -> int:

        if value <= 0:

            raise ValueError(
                "TARGET_SOURCE_COUNT must be greater than 0."
            )

        return value

    @field_validator(
        "serper_results_per_query"
    )
    @classmethod
    def validate_results_per_query(
        cls,
        value: int,
    ) -> int:

        if value <= 0:

            raise ValueError(
                "SERPER_RESULTS_PER_QUERY must be greater than 0."
            )

        return value

    @field_validator(
        "serper_max_retries"
    )
    @classmethod
    def validate_serper_retries(
        cls,
        value: int,
    ) -> int:

        if value < 0:

            raise ValueError(
                "SERPER_MAX_RETRIES cannot be negative."
            )

        return value

    @field_validator(
        "max_search_rounds"
    )
    @classmethod
    def validate_search_rounds(
        cls,
        value: int,
    ) -> int:

        if value <= 0:

            raise ValueError(
                "MAX_SEARCH_ROUNDS must be greater than 0."
            )

        return value

    @field_validator(
        "max_source_attempts"
    )
    @classmethod
    def validate_source_attempts(
        cls,
        value: int,
    ) -> int:

        if value <= 0:

            raise ValueError(
                "MAX_SOURCE_ATTEMPTS must be greater than 0."
            )

        return value

    @field_validator(
        "website_max_retries"
    )
    @classmethod
    def validate_website_retries(
        cls,
        value: int,
    ) -> int:

        if value < 0:

            raise ValueError(
                "WEBSITE_MAX_RETRIES cannot be negative."
            )

        return value

    @field_validator(
        "request_timeout_seconds"
    )
    @classmethod
    def validate_request_timeout(
        cls,
        value: int,
    ) -> int:

        if value <= 0:

            raise ValueError(
                "REQUEST_TIMEOUT_SECONDS must be greater than 0."
            )

        return value

    @field_validator(
        "website_read_max_chars"
    )
    @classmethod
    def validate_website_read_max_chars(
        cls,
        value: int,
    ) -> int:

        if value <= 0:

            raise ValueError(
                "WEBSITE_READ_MAX_CHARS must be greater than 0."
            )

        return value


# ============================================================
# GLOBAL SETTINGS INSTANCE
# ============================================================

settings = Settings()


# ============================================================
# CONFIGURATION VALIDATION
# ============================================================

def validate_settings() -> None:
    """
    Validate required runtime secrets/configuration.
    """

    if not settings.openrouter_api_key:

        raise ValueError(
            "OPENROUTER_API_KEY is missing."
        )

    if not settings.serper_api_key:

        raise ValueError(
            "SERPER_API_KEY is missing."
        )

    if not settings.openrouter_model:

        raise ValueError(
            "OPENROUTER_MODEL is missing."
        )


# ============================================================
# LLM FACTORY
# ============================================================

def get_llm(
    temperature: float | None = None,
):
    """
    Create the CrewAI LLM using the existing OpenRouter
    integration.

    Retry behavior is handled at the ResearchCrew pipeline
    boundary rather than being passed as potentially unsupported
    constructor arguments to CrewAI's LLM class.
    """

    from crewai import LLM

    validate_settings()

    extra_kwargs = {}

    if settings.openrouter_fallback_models:
        # OpenRouter-native fallback: if the primary model errors,
        # is rate-limited, or is unavailable, OpenRouter itself
        # retries the request against the next model in the list
        # server-side, with no extra round trip from us.
        extra_kwargs["extra_body"] = {
            "models": [
                settings.openrouter_model,
                *settings.openrouter_fallback_models,
            ]
        }

    return LLM(
        model=settings.openrouter_model,
        base_url=settings.openrouter_base_url,
        api_key=settings.openrouter_api_key,
        temperature=(
            temperature
            if temperature is not None
            else settings.llm_temperature
        ),
        max_tokens=settings.llm_max_tokens,
        top_p=settings.llm_top_p,
        timeout=settings.llm_timeout,
        **extra_kwargs,
    )