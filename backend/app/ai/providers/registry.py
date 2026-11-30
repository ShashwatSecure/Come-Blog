"""Provider registry resolving local/cloud LLM and embedding providers with privacy guards."""

from __future__ import annotations

from app.ai.embeddings.providers import (
    HuggingFaceEmbeddingProvider,
    LocalHashEmbeddingProvider,
    OllamaEmbeddingProvider,
)
from app.ai.providers.base import EmbeddingProvider, LLMProvider, ProviderPrivacyError
from app.ai.providers.groq import DEFAULT_GROQ_MODELS, GroqLLMProvider
from app.ai.providers.ollama import OllamaLLMProvider
from app.core.config import settings


class ProviderRegistry:
    SUPPORTED_LLM_PROVIDERS = {
        "ollama": {
            "name": "ollama",
            "label": "Ollama (Local)",
            "is_local": True,
            "requires_api_key": False,
            "purposes": ["generation", "research", "review", "embedding"],
            "default_models": ["qwen2.5:3b", "qwen3:4b", "llama3.1"],
        },
        "groq": {
            "name": "groq",
            "label": "Groq (Cloud)",
            "is_local": False,
            "requires_api_key": True,
            "purposes": ["generation", "research", "review"],
            "default_models": DEFAULT_GROQ_MODELS,
        },
    }

    SUPPORTED_EMBEDDING_PROVIDERS = {
        "local": {
            "name": "local",
            "label": "Local Hash Embeddings",
            "is_local": True,
            "requires_api_key": False,
            "purposes": ["embedding"],
            "default_models": ["local-hash-384"],
        },
        "ollama": {
            "name": "ollama",
            "label": "Ollama Embeddings (Local)",
            "is_local": True,
            "requires_api_key": False,
            "purposes": ["embedding"],
            "default_models": ["nomic-embed-text", "mxbai-embed-large"],
        },
        "huggingface": {
            "name": "huggingface",
            "label": "Hugging Face Embeddings",
            "is_local": False,
            "requires_api_key": True,
            "purposes": ["embedding"],
            "default_models": ["sentence-transformers/all-MiniLM-L6-v2"],
        },
    }

    def get_llm_provider(
        self,
        provider_name: str = "ollama",
        *,
        endpoint: str | None = None,
        api_key: str | None = None,
    ) -> LLMProvider:
        key = provider_name.strip().lower()
        if key == "ollama":
            return OllamaLLMProvider(endpoint=endpoint)
        if key == "groq":
            return GroqLLMProvider(api_key=api_key, endpoint=endpoint)
        raise ValueError(f"Unsupported LLM provider: {provider_name}")

    def get_embedding_provider(
        self,
        provider_name: str | None = None,
        *,
        model: str | None = None,
        endpoint: str | None = None,
        api_key: str | None = None,
        dimension: int | None = None,
    ) -> EmbeddingProvider:
        key = (provider_name or settings.embedding_provider).strip().lower()
        dim = dimension or settings.embedding_dimension
        if key == "local":
            return LocalHashEmbeddingProvider(model_name=model or settings.embedding_model, dimension=dim)
        if key == "ollama":
            return OllamaEmbeddingProvider(
                model_name=model or "nomic-embed-text",
                endpoint=endpoint,
                dimension=dim,
            )
        if key == "huggingface":
            return HuggingFaceEmbeddingProvider(
                api_key=api_key or "",
                model_name=model or "sentence-transformers/all-MiniLM-L6-v2",
                dimension=dim,
            )
        raise ValueError(f"Unsupported embedding provider: {key}")

    def validate_fallback(self, primary_is_local: bool, fallback_is_local: bool) -> None:
        """Never silently escalate private local data to a cloud provider unless explicitly allowed."""
        if primary_is_local and not fallback_is_local and not settings.allow_cloud_fallback:
            raise ProviderPrivacyError(
                "Cloud fallback from local inference is disabled by privacy settings (COMEBLOG_ALLOW_CLOUD_FALLBACK=false)"
            )


provider_registry = ProviderRegistry()
