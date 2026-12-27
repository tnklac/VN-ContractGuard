"""Model-tier factory returning (fast_llm, reasoning_llm) from Settings."""

from __future__ import annotations

from vn_contractguard.config import Settings, get_settings
from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.llm.providers import (
    GeminiProvider,
    OllamaProvider,
    OpenAICompatibleProvider,
)


def get_llm_providers(
    settings: Settings | None = None,
) -> tuple[BaseLLMProvider, BaseLLMProvider]:
    """Return (fast_llm, reasoning_llm) configured for the current environment."""
    cfg = settings or get_settings()
    provider = cfg.llm_provider

    if provider == "gemini":
        if not cfg.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini. Set it in .env.")
        return (
            GeminiProvider(api_key=cfg.gemini_api_key, model_name=cfg.fast_model),
            GeminiProvider(api_key=cfg.gemini_api_key, model_name=cfg.reasoning_model),
        )

    if provider == "openai":
        if not cfg.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required when LLM_PROVIDER=openai. Set it in .env.")
        return (
            OpenAICompatibleProvider(
                api_key=cfg.openai_api_key,
                model_name=cfg.fast_model,
                base_url=cfg.openai_base_url or "https://api.openai.com/v1",
            ),
            OpenAICompatibleProvider(
                api_key=cfg.openai_api_key,
                model_name=cfg.reasoning_model,
                base_url=cfg.openai_base_url or "https://api.openai.com/v1",
            ),
        )

    if provider == "ollama":
        return (
            OllamaProvider(model_name=cfg.fast_model, base_url=cfg.ollama_base_url),
            OllamaProvider(model_name=cfg.reasoning_model, base_url=cfg.ollama_base_url),
        )

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider!r}")
