"""Embedding providers: deterministic local hash embeddings, Ollama, and HuggingFace."""

from __future__ import annotations

import hashlib
import math
import re

import httpx

from app.ai.providers.base import EmbeddingProvider
from app.core.config import settings

_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 1e-12:
        return vec
    return [v / norm for v in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na <= 1e-12 or nb <= 1e-12:
        return 0.0
    return dot / (na * nb)


class LocalHashEmbeddingProvider(EmbeddingProvider):
    """Zero-dependency deterministic feature-hashing embedding provider for local/offline RAG."""

    name = "local"
    is_local = True

    def __init__(self, model_name: str | None = None, dimension: int | None = None) -> None:
        self.model_name = model_name or settings.embedding_model
        self.dimension = dimension or settings.embedding_dimension

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dimension
        tokens = _TOKEN_RE.findall(text.lower())
        if not tokens:
            return vec
        features = list(tokens)
        features.extend(f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1))
        for feat in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            val = int.from_bytes(digest, "little")
            idx = val % self.dimension
            sign = 1.0 if ((val >> 63) & 1) == 0 else -1.0
            vec[idx] += sign
        return _normalize(vec)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._embed_one(query)

    async def health_check(self) -> bool:
        return True


class OllamaEmbeddingProvider(EmbeddingProvider):
    """Local Ollama /api/embed embedding provider."""

    name = "ollama"
    is_local = True

    def __init__(
        self,
        model_name: str = "nomic-embed-text",
        endpoint: str | None = None,
        dimension: int | None = None,
    ) -> None:
        self.model_name = model_name
        self.endpoint = (endpoint or settings.ollama_host).rstrip("/")
        self.dimension = dimension or settings.embedding_dimension

    def _fit_dimension(self, vec: list[float]) -> list[float]:
        if len(vec) == self.dimension:
            return _normalize(vec)
        if len(vec) > self.dimension:
            return _normalize(vec[: self.dimension])
        return _normalize(vec + [0.0] * (self.dimension - len(vec)))

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        with httpx.Client(timeout=30.0) as client:
            res = client.post(
                f"{self.endpoint}/api/embed",
                json={"model": self.model_name, "input": texts},
            )
            res.raise_for_status()
            embeddings = res.json().get("embeddings", [])
            return [self._fit_dimension(e) for e in embeddings]

    def embed_query(self, query: str) -> list[float]:
        return self.embed_documents([query])[0]

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                res = await client.get(f"{self.endpoint}/api/tags")
                return res.status_code == 200
        except Exception:  # noqa: BLE001
            return False


class HuggingFaceEmbeddingProvider(EmbeddingProvider):
    """Hugging Face Inference API embedding provider."""

    name = "huggingface"
    is_local = False

    def __init__(
        self,
        api_key: str,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        dimension: int | None = None,
    ) -> None:
        self.api_key = api_key
        self.model_name = model_name
        self.dimension = dimension or settings.embedding_dimension

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        url = f"https://api-inference.huggingface.co/pipeline/feature-extraction/{self.model_name}"
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        with httpx.Client(timeout=30.0) as client:
            res = client.post(url, json={"inputs": texts, "options": {"wait_for_model": True}}, headers=headers)
            res.raise_for_status()
            data = res.json()
        out: list[list[float]] = []
        for item in data:
            vec = item[0] if item and isinstance(item[0], list) else item
            if len(vec) >= self.dimension:
                out.append(_normalize(vec[: self.dimension]))
            else:
                out.append(_normalize(vec + [0.0] * (self.dimension - len(vec))))
        return out

    def embed_query(self, query: str) -> list[float]:
        return self.embed_documents([query])[0]

    async def health_check(self) -> bool:
        return bool(self.api_key)
