"""Local Ollama LLM provider implementation."""

from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama

from app.ai.providers.base import LLMProvider, ProviderTransientError, retry_with_backoff
from app.core.config import settings


class OllamaLLMProvider(LLMProvider):
    name = "ollama"
    is_local = True

    def __init__(self, endpoint: str | None = None, timeout_s: float | None = None) -> None:
        self.endpoint = (endpoint or settings.ollama_host).rstrip("/")
        self.timeout_s = timeout_s or settings.ollama_timeout_s

    def get_chat_model(
        self,
        model: str,
        temperature: float = 0.4,
        reasoning: bool | None = None,
    ) -> BaseChatModel:
        return ChatOllama(
            base_url=self.endpoint,
            model=model,
            temperature=temperature,
            reasoning=reasoning,
            client_kwargs={"timeout": self.timeout_s},
        )

    async def generate(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.7,
        system_prompt: str | None = None,
    ) -> str:
        async def _call() -> str:
            chat = self.get_chat_model(model=model, temperature=temperature)
            messages = []
            if system_prompt:
                messages.append(SystemMessage(content=system_prompt))
            messages.append(HumanMessage(content=prompt))
            try:
                res = await chat.ainvoke(messages)
                return res.content if isinstance(res.content, str) else str(res.content)
            except (httpx.TimeoutException, httpx.ConnectError) as exc:
                raise ProviderTransientError(str(exc)) from exc

        return await retry_with_backoff(_call)

    async def stream(self, prompt: str, model: str, temperature: float = 0.7) -> AsyncIterator[str]:
        chat = self.get_chat_model(model=model, temperature=temperature)
        async for chunk in chat.astream([HumanMessage(content=prompt)]):
            text = chunk.content if isinstance(chunk.content, str) else str(chunk.content)
            if text:
                yield text

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                res = await client.get(f"{self.endpoint}/api/tags")
                return res.status_code == 200
        except Exception:  # noqa: BLE001
            return False

    async def list_models(self) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                res = await client.get(f"{self.endpoint}/api/tags")
                res.raise_for_status()
                models = res.json().get("models", [])
                return [m["name"] for m in models if "name" in m]
        except Exception:  # noqa: BLE001
            return [settings.ollama_model, settings.evaluator_model]
