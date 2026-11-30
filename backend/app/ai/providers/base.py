"""Abstract interfaces and retry helpers for LLM and Embedding providers."""

from __future__ import annotations

import asyncio
import random
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Callable
from typing import Any, TypeVar

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel

T = TypeVar("T")


class ProviderTransientError(Exception):
    """Retryable error such as timeout, 429 rate limit, or 5xx."""


class ProviderPrivacyError(Exception):
    """Raised when a privacy rule blocks falling back from local to cloud inference."""


async def retry_with_backoff(
    fn: Callable[[], Any],
    *,
    max_attempts: int = 3,
    base_delay_s: float = 0.25,
    max_delay_s: float = 4.0,
) -> Any:
    """Bounded exponential backoff with jitter for transient provider failures."""
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return await fn()
        except ProviderTransientError as exc:
            last_exc = exc
            if attempt >= max_attempts:
                break
            delay = min(max_delay_s, base_delay_s * (2 ** (attempt - 1))) + random.uniform(0, 0.1)
            await asyncio.sleep(delay)
    assert last_exc is not None
    raise last_exc


class LLMProvider(ABC):
    name: str
    is_local: bool = True

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.7,
        system_prompt: str | None = None,
    ) -> str:
        """Generate text for a prompt."""

    @abstractmethod
    async def stream(self, prompt: str, model: str, temperature: float = 0.7) -> AsyncIterator[str]:
        """Yield generated text chunks."""

    @abstractmethod
    async def health_check(self) -> bool:
        """Return True if the provider endpoint/credentials are reachable."""

    @abstractmethod
    async def list_models(self) -> list[str]:
        """Return available model identifiers."""

    @abstractmethod
    def get_chat_model(
        self,
        model: str,
        temperature: float = 0.4,
        reasoning: bool | None = None,
    ) -> BaseChatModel:
        """Return a LangChain BaseChatModel for LangGraph workflows."""

    async def generate_structured(
        self,
        prompt: str,
        model: str,
        schema: type[BaseModel],
        temperature: float = 0.2,
        system_prompt: str | None = None,
    ) -> BaseModel:
        """Generate structured output validated against a Pydantic schema."""
        chat = self.get_chat_model(model=model, temperature=temperature).with_structured_output(schema)
        messages: list[tuple[str, str]] = []
        if system_prompt:
            messages.append(("system", system_prompt))
        messages.append(("human", prompt))
        result = chat.invoke(messages)
        return schema.model_validate(result)


class EmbeddingProvider(ABC):
    name: str
    model_name: str
    dimension: int
    is_local: bool = True

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Generate normalized dense vectors for document chunks."""

    @abstractmethod
    def embed_query(self, query: str) -> list[float]:
        """Generate a normalized dense vector for a search query."""

    @abstractmethod
    async def health_check(self) -> bool:
        """Return True if the embedding provider is ready."""
