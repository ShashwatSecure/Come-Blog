"""Single place that constructs the chat model via the hybrid provider registry.

Kept as a function (not inlined at call sites) so tests can monkeypatch it
to return a fake/stub model instead of hitting a real LLM server.
"""

import logging
import threading

from langchain_core.language_models.chat_models import BaseChatModel

from app.ai.providers.registry import provider_registry
from app.core.config import settings
from app.core.logging import log_event

_cache: dict[tuple[str, str, str, float, bool | None], BaseChatModel] = {}
_lock = threading.Lock()


def get_llm(
    temperature: float | None = None,
    model: str | None = None,
    reasoning: bool | None = None,
    *,
    provider: str = "ollama",
    endpoint: str | None = None,
    api_key: str | None = None,
) -> BaseChatModel:
    temp = settings.ollama_temperature if temperature is None else temperature
    selected_model = settings.ollama_model if model is None else model
    resolved_endpoint = endpoint or (settings.ollama_host if provider == "ollama" else "")
    cache_key = (provider, resolved_endpoint, selected_model, temp, reasoning)
    if cache_key not in _cache or api_key:
        with _lock:
            if cache_key not in _cache or api_key:
                adapter = provider_registry.get_llm_provider(
                    provider,
                    endpoint=resolved_endpoint or None,
                    api_key=api_key,
                )
                chat_model = adapter.get_chat_model(
                    model=selected_model,
                    temperature=temp,
                    reasoning=reasoning,
                )
                if not api_key:
                    _cache[cache_key] = chat_model
                log_event(
                    logging.INFO,
                    "llm_client_created",
                    provider=provider,
                    model=selected_model,
                    temperature=temp,
                    reasoning=reasoning,
                )
                return chat_model
    else:
        log_event(logging.DEBUG, "llm_client_reused", provider=provider, model=selected_model, temperature=temp)
    return _cache[cache_key]
