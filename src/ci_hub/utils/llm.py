"""LiteLLM wrapper with retry and circuit breaker."""

from __future__ import annotations

from typing import Any, TypeVar

import pybreaker
from litellm import acompletion
from pydantic import BaseModel
from tenacity import retry, stop_after_attempt, wait_exponential

from ci_hub.config import LLMSettings
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)

_llm_breaker = pybreaker.CircuitBreaker(
    fail_max=5,
    reset_timeout=60,
    name="llm_circuit_breaker",
)


class LiteLLMWrapper:
    """Thin async wrapper around LiteLLM with retry + circuit breaker."""

    def __init__(self, settings: LLMSettings) -> None:
        self.settings = settings

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    async def acomplete(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> str:
        model = model or self.settings.model
        temperature = temperature if temperature is not None else self.settings.temperature
        max_tokens = max_tokens or self.settings.max_tokens

        response = await _llm_breaker.call_async(
            acompletion,
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            api_key=self.settings.api_key,
            timeout=self.settings.request_timeout,
            **kwargs,
        )
        content: str = response.choices[0].message.content or ""
        return content

    async def acomplete_structured(
        self,
        messages: list[dict[str, str]],
        response_model: type[T],
        *,
        model: str | None = None,
        **kwargs: Any,
    ) -> T:
        """Call LLM and parse the response into a Pydantic model."""
        raw = await self.acomplete(
            messages,
            model=model,
            response_format={"type": "json_object"},
            **kwargs,
        )
        return response_model.model_validate_json(raw)
