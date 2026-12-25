"""Abstract base class for async LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod


class BaseLLMProvider(ABC):
    """Async interface implemented by all LLM providers."""

    model_name: str = "unknown"
    total_calls: int = 0
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = False,
    ) -> str:
        """Generate a completion for the given prompt."""
