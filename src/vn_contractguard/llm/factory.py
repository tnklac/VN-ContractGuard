"""Model-tier factory returning (fast_llm, reasoning_llm) from Settings."""

from __future__ import annotations

from vn_contractguard.config import Settings, get_settings
from vn_contractguard.llm.base import BaseLLMProvider
from vn_contractguard.llm.providers import (
    GeminiProvider,
    HeuristicOfflineProvider,
    OllamaProvider,
    OpenAICompatibleProvider,
)


def get_llm_providers(
    settings: Settings | None = None,
) -> tuple[BaseLLMProvider, BaseLLMProvider]:
    """Return (fast_llm, reasoning_llm) configured for the current environment."""
    cfg = settings or get_settings()
    provider = cfg.llm_provider

    if provider == "gemini" and cfg.gemini_api_key:
        return (
            GeminiProvider(api_key=cfg.gemini_api_key, model_name=cfg.fast_model),
            GeminiProvider(api_key=cfg.gemini_api_key, model_name=cfg.reasoning_model),
        )

    if provider == "openai" and cfg.openai_api_key:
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

    return (
        HeuristicOfflineProvider(model_name=f"heuristic-{cfg.fast_model}"),
        HeuristicOfflineProvider(model_name=f"heuristic-{cfg.reasoning_model}"),
    )
