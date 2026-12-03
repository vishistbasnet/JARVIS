"""
Central configuration for JARVIS.

All configuration is loaded from environment variables (typically via a
`.env` file, see `.env.example`). No secrets ever live in source code.

Why pydantic-settings instead of plain os.getenv() calls scattered around
the codebase:
  - Validation happens once, at startup, in one place. If LLM_API_KEY is
    missing, we find out immediately with a clear error instead of an
    obscure failure three tool calls deep.
  - Every other module imports a single, typed `settings` object instead
    of re-reading environment variables everywhere.
  - It's easy to extend later (new API keys, new feature flags) without
    changing the modules that consume `settings`.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_DB_PATH = DATA_DIR / "memory.db"


class Settings(BaseSettings):
    """
    Application settings, populated from environment variables / `.env`.

    Field names map to environment variable names (case-insensitive).
    E.g. `llm_api_key` reads from `LLM_API_KEY`.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # unrelated env vars on the machine shouldn't error
    )

    # --- LLM provider -----------------------------------------------------
    llm_provider: str = Field(
        default="gemini",
        description="LLM provider used by JARVIS.",
    )
    llm_api_key: str = Field(
        default="",
        description="API key for the configured LLM provider.",
    )
    llm_model: str = Field(
        default="gemini-3.5-flash-lite",
        description="Model used for JARVIS conversations.",
    )
    # --- Web search --------------------------------------------------------
    tavily_api_key: str = Field(
        default="",
        description="API key for Tavily web search.",
    )
    # --- Speech -------------------------------------------------------------
    stt_model_size: str = Field(
        default="base",
        description="faster-whisper model size: tiny, base, small, medium, large.",
    )
    tts_engine: str = Field(
        default="edge-tts",
        description="'edge-tts' (online, natural voice) or 'pyttsx3' "
        "(offline, robotic but always available).",
    )
    tts_voice: str = Field(
        default="en-US-GuyNeural",
        description="Voice name, used only when tts_engine is 'edge-tts'.",
    )

    custom_apps: dict[str, str] = Field(
        default_factory=dict,
        description='Extra apps JARVIS may open and close, as JSON: '
        '{"vs code": "C:\\\\Path\\\\To\\\\Code.exe"}.',
    )
    single_call_chat: bool = Field(
        default=True,
        description="Answer plain conversation from the tool-check reply "
        "instead of making a second Gemini call.",
    )
    tts_rate: str = Field(
        default="+10%",
        description="Speech speed for edge-tts, e.g. '+0%', '+15%'.",
    )
    stt_beam_size: int = Field(
        default=1,
        ge=1,
        description="Whisper beam size. 1 is fastest; 5 is slightly more accurate.",
    )
    stt_endpointing: bool = Field(
        default=True,
        description="Stop recording shortly after you finish speaking "
        "instead of always recording the full listen window.",
    )
    stt_silence_seconds: float = Field(
        default=0.8,
        gt=0,
        description="Silence that ends a recording once speech was heard.",
    )
    stt_speech_threshold: float = Field(
        default=0.01,
        gt=0,
        description="Loudness (RMS) that counts as speech when endpointing.",
    )
    stt_initial_prompt: str = Field(
        default="Jarvis, PC, computer, restart, shut down, lock, sleep, open.",
        description="Vocabulary hint for Whisper so it hears 'restart' and "
        "'shut down' correctly. Leave empty to disable.",
    )
    fast_tool_responses: bool = Field(
        default=True,
        description="For simple successful actions (open app, lock, sleep...) "
        "speak the tool's own message instead of making a second LLM call.",
    )

    # --- Wake word ----------------------------------------------------------
    wake_word_enabled: bool = Field(
        default=False,
        description="If true, JARVIS only responds after hearing the wake word.",
    )
    wake_word: str = Field(default="jarvis")
    wake_word_aliases: str = Field(
        default="",
        description="Extra comma-separated spellings Whisper may produce.",
    )
    wake_window_seconds: float = Field(default=3.0, gt=0)
    wake_session_seconds: float = Field(
        default=300.0,
        gt=0,
        description="After the wake word, JARVIS stays awake until this many "
        "seconds pass with no speech (default 5 minutes), or until you say "
        "a sleep phrase such as 'go to sleep'.",
    )
    wake_sleep_phrases: str = Field(
        default="",
        description="Extra comma-separated phrases that put JARVIS to sleep.",
    )
    listen_seconds: float = Field(
        default=10.0,
        gt=0,
        description="Longest JARVIS listens for one command, in seconds.",
    )
    wake_energy_threshold: float = Field(
        default=0.01,
        gt=0,
        description="Loudness needed before audio is checked for the wake word.",
    )

    # --- App behavior ---------------------------------------------------
    app_name: str = Field(default="JARVIS")
    log_level: str = Field(default="INFO")
    database_path: Path = Field(default=DEFAULT_DB_PATH)

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        valid = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = value.upper()
        if upper not in valid:
            raise ValueError(f"log_level must be one of {valid}, got {value!r}")
        return upper

    def require_llm_key(self) -> None:
        """
        Raise a clear, actionable error if the LLM API key is missing.

        Called explicitly at the point features actually need the LLM
        (rather than at import time), so e.g. running unit tests for the
        calculator doesn't require an API key to be set at all.
        """
        if not self.llm_api_key:
            raise RuntimeError(
                "LLM_API_KEY is not set. Copy .env.example to .env and fill "
                "in your API key before starting JARVIS."
            )


# Singleton settings instance. Import this everywhere:
#   from config import settings
settings = Settings()