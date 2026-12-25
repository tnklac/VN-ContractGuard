"""Application configuration loaded from environment variables / .env."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime settings for VN-ContractGuard."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_provider: Literal["heuristic", "gemini", "openai", "ollama"] = "heuristic"
    fast_model: str = "gemini-2.5-flash"
    reasoning_model: str = "gemini-2.5-pro"

    gemini_api_key: str = ""
    openai_api_key: str = ""
    openai_base_url: str = ""
    ollama_base_url: str = "http://localhost:11434"
    tavily_api_key: str = ""

    max_rag_retries: int = Field(default=2, ge=0, le=5)
    max_debate_rounds: int = Field(default=2, ge=1, le=5)
    mcp_transport: Literal["in_process", "stdio"] = "in_process"

    laws_dir: Path = Field(default_factory=lambda: _PROJECT_ROOT / "data" / "laws")


def get_settings() -> Settings:
    """Return a freshly loaded Settings instance."""
    return Settings()
