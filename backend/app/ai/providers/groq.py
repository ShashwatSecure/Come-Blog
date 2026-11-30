"""Cloud Groq LLM provider implementation."""

from __future__ import annotations

from collections.abc import AsyncIterator

from groq import APIConnectionError, APITimeoutError, AsyncGroq, RateLimitError
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI

from app.ai.providers.base import LLMProvider, ProviderTransientError, retry_with_backoff
from app.core.config import settings

GROQ_OPENAI_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_GROQ_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "mixtral-8x7b-32768",
]


class GroqLLMProvider(LLMProvider):
    name = "groq"
    is_local = False

    def __init__(self, api_key: str | None = None, endpoint: str | None = None, timeout_s: float = 60.0) -> None:
        self.api_key = (api_key or settings.groq_api_key).strip()
        self.endpoint = (endpoint or GROQ_OPENAI_BASE_URL).rstrip("/")
        self.timeout_s = timeout_s

    def get_chat_model(
        self,
        model: str,
        temperature: float = 0.4,
        reasoning: bool | None = None,
    ) -> BaseChatModel:
        if not self.api_key:
            raise ValueError("Groq API key is required")
        return ChatOpenAI(
            base_url=self.endpoint,
            api_key=self.api_key,
            model=model,
            temperature=temperature,
            timeout=self.timeout_s,
        )

    async def generate(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.7,
        system_prompt: str | None = None,
    ) -> str:
        if not self.api_key:
            raise ValueError("Groq API key is required")
        client = AsyncGroq(api_key=self.api_key, timeout=self.timeout_s)
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        async def _call() -> str:
            try:
                resp = await client.chat.completions.create(
                    model=model,
                    messages=messages,  # type: ignore[arg-type]
                    temperature=temperature,
                )
                return resp.choices[0].message.content or ""
            except (APITimeoutError, APIConnectionError, RateLimitError) as exc:
                raise ProviderTransientError(str(exc)) from exc

        return await retry_with_backoff(_call)

    async def stream(self, prompt: str, model: str, temperature: float = 0.7) -> AsyncIterator[str]:
        if not self.api_key:
            raise ValueError("Groq API key is required")
        client = AsyncGroq(api_key=self.api_key, timeout=self.timeout_s)
        stream = await client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
            stream=True,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if delta:
                yield delta

    async def health_check(self) -> bool:
        if not self.api_key:
            return False
        try:
            client = AsyncGroq(api_key=self.api_key, timeout=5.0)
            await client.models.list()
            return True
        except Exception:  # noqa: BLE001
            return False

    async def list_models(self) -> list[str]:
        if not self.api_key:
            return list(DEFAULT_GROQ_MODELS)
        try:
            client = AsyncGroq(api_key=self.api_key, timeout=5.0)
            res = await client.models.list()
            ids = [m.id for m in res.data if getattr(m, "id", None)]
            return ids or list(DEFAULT_GROQ_MODELS)
        except Exception:  # noqa: BLE001
            return list(DEFAULT_GROQ_MODELS)
