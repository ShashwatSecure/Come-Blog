# Step 3 — Hybrid AI Provider Registry & Encrypted Credentials

## Goal
Decouple LLM and embedding execution behind clean provider interfaces (`LLMProvider` and `EmbeddingProvider`), support local (Ollama, local hash embeddings) and cloud (Groq, Hugging Face) providers independently, encrypt API keys at rest, enforce privacy-preserving fallback rules, and add bounded exponential backoff retries.

## Changes Implemented

### AI Provider Layer (`backend/app/ai/providers/` & `backend/app/ai/embeddings/`)
- `providers/base.py`: `LLMProvider` and `EmbeddingProvider` abstract interfaces, `ProviderTransientError`, `ProviderPrivacyError`, and `retry_with_backoff()`.
- `providers/ollama.py`: `OllamaLLMProvider` wrapping `ChatOllama` + `/api/tags` discovery and transient retries.
- `providers/groq.py`: `GroqLLMProvider` using `AsyncGroq` + OpenAI-compatible `ChatOpenAI` for LangGraph structured output.
- `embeddings/providers.py`: `LocalHashEmbeddingProvider`, `OllamaEmbeddingProvider`, `HuggingFaceEmbeddingProvider`, and `cosine_similarity()`.
- `providers/registry.py`: `ProviderRegistry` resolving LLM and embedding adapters + `validate_fallback()` blocking silent local-to-cloud escalation unless `COMEBLOG_ALLOW_CLOUD_FALLBACK=true`.

### Provider Configuration Module (`backend/app/modules/provider/`)
- `crypto.py`: Fernet symmetric encryption (`encrypt_secret`, `decrypt_secret`) for API keys in `provider_credentials`.
- `schemas.py`, `repository.py`, `service.py`: CRUD, default-per-purpose management, connection testing (`test_configuration`), and strict secret redaction (`has_secret: bool`).
- `backend/app/api/v1/providers.py`: `/api/v1/providers`, `/api/v1/providers/models`, `/api/v1/providers/configurations`, `/api/v1/providers/configurations/{id}/test`.
- Refactored `backend/app/graph/llm.py` to delegate through `provider_registry` while preserving the `get_llm()` monkeypatch test seam.

### Verification
- `ruff check backend`: passed.
- `pytest backend/tests/test_providers.py backend/tests/test_nodes.py`: 16/16 passed.
