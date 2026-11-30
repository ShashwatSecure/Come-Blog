# Come-Blog --- Complete Project Architecture & Implementation Plan

**Product direction:** Hybrid AI + Vue.js\
**Architecture:** Multi-user, knowledge-grounded AI content management
and publishing platform\
**Backend:** FastAPI modular monolith\
**Frontend:** Vue 3 + TypeScript

------------------------------------------------------------------------

## 1. Product Definition

Come-Blog evolves from a local-first AI blog generator into a multi-user
knowledge-grounded AI publishing platform.

Users can:

-   Create workspaces and manage multiple blogs.
-   Upload documents and build private knowledge bases.
-   Search documents using semantic and keyword retrieval.
-   Generate articles grounded in their own documents.
-   Select local or cloud AI models.
-   Inspect citations and unsupported claims.
-   Edit, version, export, and publish articles.
-   Review generation history and evaluation metrics.

### Example user journey

1.  A user creates a workspace called `Distributed Systems`.
2.  They upload Kafka documentation, research papers, and Markdown
    notes.
3.  The platform parses and indexes those documents.
4.  The user creates a blog called `Engineering Journal`.
5.  They enter a topic and select a knowledge base.
6.  The research engine retrieves relevant chunks.
7.  The LLM creates an outline and writes the article section by
    section.
8.  A validation stage checks citations and content quality.
9.  The user reviews and edits the article.
10. The user publishes or exports the article.

The defining product characteristic is traceable, source-grounded
content rather than generic LLM-generated text.

------------------------------------------------------------------------

## 2. Recommended Technology Stack

  -----------------------------------------------------------------------
  Layer                   Technology              Responsibility
  ----------------------- ----------------------- -----------------------
  Frontend                Vue 3, TypeScript       User interface

  Styling                 Tailwind CSS            Responsive UI

  State management        Pinia                   Shared application
                                                  state

  Routing                 Vue Router              Navigation and route
                                                  guards

  Backend                 Python, FastAPI         APIs and business logic

  ORM                     SQLAlchemy 2.x          Database access

  Migrations              Alembic                 Schema versioning

  AI orchestration        LangGraph               Stateful generation
                                                  workflows

  LLM integration         Provider adapter layer  Local/cloud model
                                                  abstraction

  Local inference         Ollama                  Local model execution

  Cloud inference         Groq and other          Hosted inference
                          supported providers     

  Embeddings              Hugging Face or         Vector generation
                          compatible embedding    
                          provider                

  Database                PostgreSQL              Relational persistence

  Vector search           PgVector                Semantic retrieval

  Background jobs         Celery + Redis          Asynchronous processing

  File storage            Local persistent        Original documents and
                          storage / S3-compatible artifacts
                          storage                 

  Backend testing         Pytest, HTTPX           Unit and API tests

  Frontend testing        Vitest                  Component and store
                                                  tests

  Deployment              Docker, Docker Compose  Containerized
                                                  deployment

  Observability           Structured logs,        Monitoring
                          Prometheus, Grafana     
  -----------------------------------------------------------------------

### Architectural choices

-   Use PostgreSQL as the primary database; do not introduce MongoDB
    initially.
-   Use PgVector rather than a separate vector database.
-   Use Redis for job brokering and transient caching, not as the
    primary data store.
-   Use LangGraph for stateful generation orchestration, while keeping
    business logic independent of it.
-   Treat Ollama as one provider, not as a dependency of the entire
    application.
-   Start with a modular monolith rather than microservices.
-   Use SQLAlchemy 2.x with explicit transaction boundaries and Alembic
    migrations.

------------------------------------------------------------------------

## 3. High-Level System Architecture

``` mermaid
flowchart TB
    U[User / Browser]

    subgraph Frontend["Vue 3 Frontend"]
        UI[Vue Components]
        PINIA[Pinia State]
        API_CLIENT[API Client]
    end

    subgraph Backend["FastAPI Modular Monolith"]
        AUTH[Authentication and Authorization]
        WS[Workspace and Blog Management]
        DOC[Document Management]
        RAG[RAG Service]
        GEN[Generation Orchestrator]
        CMS[Content Management]
        PROVIDER[AI Provider Registry]
    end

    subgraph Async["Background Processing"]
        REDIS[Redis Broker]
        WORKER[Celery Workers]
        INGEST[Document Ingestion]
        GENERATE[Article Generation]
        EVALUATE[Evaluation]
    end

    subgraph Storage["Persistence"]
        PG[(PostgreSQL + PgVector)]
        FILES[Document and Artifact Storage]
    end

    subgraph AI["Model Providers"]
        OLLAMA[Ollama]
        GROQ[Groq]
        CLOUD[Other Cloud Providers]
        HF[Embedding Models]
    end

    U --> UI
    UI --> PINIA
    PINIA --> API_CLIENT
    API_CLIENT --> AUTH
    API_CLIENT --> WS
    API_CLIENT --> DOC
    API_CLIENT --> CMS
    API_CLIENT --> GEN

    DOC --> REDIS
    GEN --> REDIS
    REDIS --> WORKER
    WORKER --> INGEST
    WORKER --> GENERATE
    WORKER --> EVALUATE

    INGEST --> FILES
    INGEST --> RAG
    RAG --> PG
    GENERATE --> RAG
    GENERATE --> PROVIDER
    EVALUATE --> PROVIDER

    WS --> PG
    DOC --> PG
    CMS --> PG
    AUTH --> PG

    PROVIDER --> OLLAMA
    PROVIDER --> GROQ
    PROVIDER --> CLOUD
    PROVIDER --> HF
```

### Component responsibilities

  -----------------------------------------------------------------------
  Component                           Responsibility
  ----------------------------------- -----------------------------------
  Vue frontend                        User interaction and presentation

  FastAPI                             Validation, authentication,
                                      business logic, and API
                                      orchestration

  PostgreSQL                          Users, workspaces, documents,
                                      articles, jobs, and metadata

  PgVector                            Embeddings and similarity search

  Redis                               Job broker, caching, and transient
                                      coordination

  Celery                              Background task execution

  RAG service                         Retrieval, ranking, context
                                      construction, and citations

  Generation orchestrator             Multi-stage LLM workflow

  Provider registry                   Model selection and provider
                                      integration

  Object storage                      Original documents and generated
                                      artifacts
  -----------------------------------------------------------------------

### Why a modular monolith?

The API modules should have clear domain boundaries but initially run as
one backend application. The worker process can run separately while
reusing the same application code.

This provides clean separation, simpler transactions, easier testing,
and lower deployment complexity without premature distributed-system
overhead.

------------------------------------------------------------------------

## 4. Backend Project Structure

``` text
come-blog/
├── frontend/
│   └── src/
│       ├── assets/
│       ├── components/
│       ├── layouts/
│       ├── pages/
│       ├── router/
│       ├── stores/
│       ├── services/
│       ├── composables/
│       ├── types/
│       └── main.ts
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── auth.py
│   │   │       ├── workspaces.py
│   │   │       ├── blogs.py
│   │   │       ├── documents.py
│   │   │       ├── knowledge.py
│   │   │       ├── generation.py
│   │   │       ├── articles.py
│   │   │       ├── providers.py
│   │   │       └── evaluations.py
│   │   │
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── security.py
│   │   │   ├── exceptions.py
│   │   │   ├── logging.py
│   │   │   └── dependencies.py
│   │   │
│   │   ├── modules/
│   │   │   ├── auth/
│   │   │   ├── workspace/
│   │   │   ├── blog/
│   │   │   ├── document/
│   │   │   ├── knowledge/
│   │   │   ├── generation/
│   │   │   ├── article/
│   │   │   ├── provider/
│   │   │   └── evaluation/
│   │   │
│   │   ├── ai/
│   │   │   ├── providers/
│   │   │   │   ├── base.py
│   │   │   │   ├── ollama.py
│   │   │   │   ├── groq.py
│   │   │   │   └── registry.py
│   │   │   ├── embeddings/
│   │   │   ├── retrieval/
│   │   │   ├── prompts/
│   │   │   ├── workflows/
│   │   │   └── evaluation/
│   │   │
│   │   ├── workers/
│   │   │   ├── celery_app.py
│   │   │   ├── ingestion_tasks.py
│   │   │   ├── generation_tasks.py
│   │   │   └── evaluation_tasks.py
│   │   │
│   │   ├── infrastructure/
│   │   │   ├── database/
│   │   │   ├── storage/
│   │   │   ├── cache/
│   │   │   └── repositories/
│   │   │
│   │   └── main.py
│   │
│   ├── migrations/
│   ├── tests/
│   ├── pyproject.toml
│   └── Dockerfile
│
├── infrastructure/
├── docs/
├── docker-compose.yml
├── .env.example
└── README.md
```

### Module structure

For example:

``` text
modules/document/
├── models.py
├── schemas.py
├── repository.py
├── service.py
├── processor.py
└── exceptions.py
```

-   `models.py`: SQLAlchemy entities.
-   `schemas.py`: Pydantic request and response schemas.
-   `repository.py`: Database access.
-   `service.py`: Business logic.
-   `processor.py`: Document parsing and processing.
-   `exceptions.py`: Domain-specific errors.

Keep API handlers thin. They should validate requests, invoke
application services, and return responses---not contain business logic
or raw SQL.

------------------------------------------------------------------------

## 5. Database Design

The database must support:

1.  Multiple users.
2.  Multiple workspaces per user.
3.  Multiple blogs per workspace.
4.  Multiple knowledge bases.
5.  Multiple documents per knowledge base.
6.  Multiple articles per blog.
7.  Article version history.
8.  Asynchronous generation jobs.
9.  Model provider configurations.
10. RAG evaluation and source traceability.

### 5.1 Entity relationships

``` mermaid
erDiagram
    USERS ||--o{ WORKSPACE_MEMBERS : joins
    WORKSPACES ||--o{ WORKSPACE_MEMBERS : contains
    WORKSPACES ||--o{ BLOGS : owns
    WORKSPACES ||--o{ KNOWLEDGE_BASES : owns
    KNOWLEDGE_BASES ||--o{ DOCUMENTS : contains
    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : produces
    WORKSPACES ||--o{ PROVIDER_CONFIGS : configures
    BLOGS ||--o{ ARTICLES : contains
    ARTICLES ||--o{ ARTICLE_VERSIONS : has
    ARTICLES ||--o{ GENERATION_JOBS : generates
    GENERATION_JOBS ||--o{ GENERATION_RUNS : executes
    GENERATION_RUNS ||--o{ CITATIONS : references
    DOCUMENT_CHUNKS ||--o{ CITATIONS : supports
    WORKSPACES ||--o{ EVALUATION_RUNS : evaluates
```

### 5.2 Core tables

#### Authentication and workspace

  Table                 Important fields
  --------------------- ----------------------------------------
  `users`               id, email, password_hash, created_at
  `workspaces`          id, name, slug, owner_id
  `workspace_members`   workspace_id, user_id, role, joined_at

Workspace roles:

-   OWNER
-   ADMIN
-   EDITOR
-   VIEWER

Every workspace-owned resource must be scoped to the authenticated
user's workspace membership.

#### Blog and article management

  -----------------------------------------------------------------------
  Table                               Important fields
  ----------------------------------- -----------------------------------
  `blogs`                             id, workspace_id, name,
                                      description, slug, settings

  `articles`                          id, blog_id, title, slug, status,
                                      current_version_id

  `article_versions`                  id, article_id, version_number,
                                      content, created_by
  -----------------------------------------------------------------------

Suggested article statuses:

-   DRAFT
-   GENERATING
-   IN_REVIEW
-   READY
-   PUBLISHED
-   ARCHIVED

Article versions should be immutable after creation. Editing should
create a new version rather than overwrite the previous version.

#### Knowledge management

  -----------------------------------------------------------------------
  Table                               Important fields
  ----------------------------------- -----------------------------------
  `knowledge_bases`                   id, workspace_id, name, description

  `documents`                         id, knowledge_base_id, filename,
                                      mime_type, checksum, status

  `document_versions`                 id, document_id, version_number,
                                      checksum, storage_key

  `document_chunks`                   id, document_version_id,
                                      chunk_index, content, metadata,
                                      embedding
  -----------------------------------------------------------------------

A chunk should retain source metadata such as page, section, source
type, chunk index, and embedding model/version.

Example metadata:

``` json
{
  "page": 12,
  "section": "Consumer Groups",
  "source_type": "pdf",
  "chunk_index": 2,
  "embedding_model": "configured-model"
}
```

**Embedding dimension decision:** The vector dimension depends on the
selected embedding model. Start with one configured embedding model and
dimension per knowledge-base index. Changing embedding models requires
re-embedding existing chunks. If supporting multiple dimensions, use
separate embedding tables or another explicitly versioned storage
strategy.

#### AI provider configuration

  -----------------------------------------------------------------------
  Table                               Important fields
  ----------------------------------- -----------------------------------
  `provider_configs`                  id, workspace_id, provider, model,
                                      endpoint, config

  `provider_credentials`              id, provider_config_id,
                                      encrypted_secret

  `model_usage`                       id, generation_run_id,
                                      input_tokens, output_tokens,
                                      latency_ms
  -----------------------------------------------------------------------

Never store raw API keys in ordinary configuration JSON or expose them
to the frontend.

#### Generation and evaluation

  Table               Important fields
  ------------------- --------------------------------------------------
  `generation_jobs`   id, article_id, status, progress, created_at
  `generation_runs`   id, job_id, stage, model, status, metrics
  `citations`         id, generation_run_id, chunk_id, article_section
  `evaluation_runs`   id, generation_run_id, metrics, results

Keep job execution state separate from article content. This allows
failed generation attempts to be retried without losing existing drafts.

### 5.3 Initial PostgreSQL DDL

This is a starting schema, not the complete production migration set.

``` sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE users (
    id UUID PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE workspaces (
    id UUID PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    owner_id UUID NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE workspace_members (
    workspace_id UUID REFERENCES workspaces(id),
    user_id UUID REFERENCES users(id),
    role VARCHAR(20) NOT NULL,
    PRIMARY KEY (workspace_id, user_id)
);

CREATE TABLE blogs (
    id UUID PRIMARY KEY,
    workspace_id UUID NOT NULL REFERENCES workspaces(id),
    name VARCHAR(150) NOT NULL,
    slug VARCHAR(180) NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (workspace_id, slug)
);

CREATE TABLE knowledge_bases (
    id UUID PRIMARY KEY,
    workspace_id UUID NOT NULL REFERENCES workspaces(id),
    name VARCHAR(150) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE documents (
    id UUID PRIMARY KEY,
    knowledge_base_id UUID NOT NULL
        REFERENCES knowledge_bases(id),
    filename TEXT NOT NULL,
    checksum VARCHAR(128) NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE document_chunks (
    id UUID PRIMARY KEY,
    document_id UUID NOT NULL REFERENCES documents(id),
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    metadata JSONB DEFAULT '{}',
    embedding VECTOR(768),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (document_id, chunk_index)
);

CREATE TABLE articles (
    id UUID PRIMARY KEY,
    blog_id UUID NOT NULL REFERENCES blogs(id),
    title VARCHAR(500) NOT NULL,
    slug VARCHAR(550),
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE article_versions (
    id UUID PRIMARY KEY,
    article_id UUID NOT NULL REFERENCES articles(id),
    version_number INTEGER NOT NULL,
    content JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (article_id, version_number)
);

CREATE TABLE generation_jobs (
    id UUID PRIMARY KEY,
    article_id UUID REFERENCES articles(id),
    status VARCHAR(30) NOT NULL,
    progress INTEGER DEFAULT 0,
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE INDEX idx_blogs_workspace
ON blogs(workspace_id);

CREATE INDEX idx_documents_knowledge_base
ON documents(knowledge_base_id);

CREATE INDEX idx_articles_blog
ON articles(blog_id);

CREATE INDEX idx_jobs_status
ON generation_jobs(status);

CREATE INDEX idx_chunks_embedding
ON document_chunks
USING hnsw (embedding vector_cosine_ops);
```

The `VECTOR(768)` dimension is illustrative. Replace it with the actual
dimension of the chosen embedding model.

Before production, add appropriate cascade behavior, foreign-key
indexes, metadata indexes, workspace authorization constraints, and
migration-managed extension setup. Consider using `document_version_id`
rather than `document_id` as the chunk's direct parent so old and new
document indexes can coexist safely.

------------------------------------------------------------------------

## 6. REST API Design

Use versioned endpoints under `/api/v1`.

### 6.1 Authentication

  Method   Endpoint           Purpose
  -------- ------------------ ------------------------
  POST     `/auth/register`   Register user
  POST     `/auth/login`      Authenticate user
  POST     `/auth/refresh`    Refresh access token
  POST     `/auth/logout`     Revoke refresh session
  GET      `/auth/me`         Get current user

Use short-lived access tokens and rotating refresh tokens. Store refresh
credentials securely, preferably using HttpOnly, Secure cookies.

### 6.2 Workspace and blog management

  Method   Endpoint                     Purpose
  -------- ---------------------------- ----------------------------
  POST     `/workspaces`                Create workspace
  GET      `/workspaces`                List accessible workspaces
  GET      `/workspaces/{id}`           Workspace details
  PATCH    `/workspaces/{id}`           Update workspace
  POST     `/workspaces/{id}/members`   Add/invite member
  POST     `/workspaces/{id}/blogs`     Create blog
  GET      `/workspaces/{id}/blogs`     List blogs
  GET      `/blogs/{id}`                Blog details
  PATCH    `/blogs/{id}`                Update blog
  DELETE   `/blogs/{id}`                Delete blog

### 6.3 Knowledge base and documents

  Method   Endpoint                             Purpose
  -------- ------------------------------------ -----------------------
  POST     `/workspaces/{id}/knowledge-bases`   Create knowledge base
  GET      `/workspaces/{id}/knowledge-bases`   List knowledge bases
  POST     `/knowledge-bases/{id}/documents`    Upload document
  GET      `/knowledge-bases/{id}/documents`    List documents
  GET      `/documents/{id}`                    Document details
  DELETE   `/documents/{id}`                    Delete document
  POST     `/documents/{id}/reindex`            Re-index document
  GET      `/documents/{id}/status`             Ingestion status

Document upload should return `202 Accepted` because processing occurs
asynchronously.

Example response:

``` json
{
  "document_id": "uuid",
  "status": "PROCESSING",
  "message": "Document queued for ingestion"
}
```

### 6.4 RAG APIs

  Method   Endpoint                         Purpose
  -------- -------------------------------- ------------------------------
  POST     `/knowledge-bases/{id}/search`   Semantic/hybrid search
  POST     `/knowledge-bases/{id}/ask`      Ask questions over documents
  GET      `/knowledge-bases/{id}/stats`    Knowledge-base statistics

Example request:

``` json
{
  "query": "How does Kafka rebalance partitions?",
  "top_k": 5,
  "filters": {
    "document_ids": ["uuid-1", "uuid-2"]
  }
}
```

Example response:

``` json
{
  "results": [
    {
      "chunk_id": "uuid",
      "document_id": "uuid",
      "content": "Consumer group rebalancing...",
      "score": 0.89,
      "source": {
        "filename": "kafka-notes.pdf",
        "page": 12,
        "section": "Consumer Groups"
      }
    }
  ]
}
```

Scores are illustrative.

### 6.5 AI provider APIs

  Method   Endpoint                                Purpose
  -------- --------------------------------------- --------------------------
  GET      `/providers`                            List supported providers
  GET      `/providers/models`                     List available models
  POST     `/providers/configurations`             Configure provider
  GET      `/providers/configurations`             List configurations
  POST     `/providers/configurations/{id}/test`   Test connection
  PATCH    `/providers/configurations/{id}`        Update configuration
  DELETE   `/providers/configurations/{id}`        Remove configuration

Example configuration:

``` json
{
  "provider": "ollama",
  "model": "llama3.1",
  "endpoint": "http://localhost:11434",
  "purpose": "generation"
}
```

The endpoint must be reachable from the backend or worker, not merely
from the user's browser.

### 6.6 Article and generation APIs

  Method   Endpoint                         Purpose
  -------- -------------------------------- -------------------------------
  POST     `/blogs/{id}/articles`           Create article
  GET      `/blogs/{id}/articles`           List articles
  GET      `/articles/{id}`                 Article details
  PATCH    `/articles/{id}`                 Edit article metadata/content
  GET      `/articles/{id}/versions`        Version history
  POST     `/articles/{id}/generate`        Start generation
  POST     `/articles/{id}/regenerate`      Regenerate article/section
  POST     `/articles/{id}/publish`         Publish article
  POST     `/articles/{id}/archive`         Archive article
  GET      `/generation-jobs/{id}`          Job status
  POST     `/generation-jobs/{id}/cancel`   Cancel job

Example generation request:

``` json
{
  "topic": "Kafka Consumer Groups",
  "knowledge_base_ids": ["uuid-1"],
  "provider_config_id": "uuid-2",
  "generation_config": {
    "tone": "technical",
    "target_words": 1800,
    "include_examples": true,
    "citation_required": true
  }
}
```

Example response:

``` json
{
  "job_id": "uuid",
  "article_id": "uuid",
  "status": "QUEUED",
  "status_url": "/api/v1/generation-jobs/uuid"
}
```

Use Server-Sent Events for generation progress:

`GET /api/v1/generation-jobs/{id}/events`

Example events:

``` text
event: stage_update
data: {"stage":"research","progress":20}

event: stage_update
data: {"stage":"writing","progress":55}

event: stage_update
data: {"stage":"review","progress":85}

event: completed
data: {"status":"COMPLETED"}
```

SSE is sufficient because progress updates primarily flow from server to
browser. WebSockets are unnecessary initially.

### 6.7 Evaluation APIs

  Method   Endpoint                      Purpose
  -------- ----------------------------- ---------------------
  POST     `/evaluations`                Start evaluation
  GET      `/evaluations`                List evaluations
  GET      `/evaluations/{id}`           Evaluation details
  GET      `/evaluations/{id}/results`   Metrics and results

Evaluation should be independently runnable against different models,
prompts, and retrieval configurations.

------------------------------------------------------------------------

## 7. Hybrid AI Provider Architecture

The generation pipeline should not be coupled to any specific model
provider.

### 7.1 LLM provider abstraction

``` python
from abc import ABC, abstractmethod
from typing import AsyncIterator


class LLMProvider(ABC):

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.7
    ) -> str:
        pass

    @abstractmethod
    async def stream(
        self,
        prompt: str,
        model: str
    ) -> AsyncIterator[str]:
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        pass
```

Suggested structure:

``` text
providers/
├── base.py
├── ollama.py
├── groq.py
├── huggingface.py
└── registry.py
```

Example usage:

``` python
provider = provider_registry.get(
    provider_name="ollama"
)

result = await provider.generate(
    prompt=prompt,
    model="llama3.1"
)
```

### 7.2 Separate LLM and embedding providers

Do not assume every LLM provider supports embeddings.

Define separate interfaces:

-   `LLMProvider`
-   `EmbeddingProvider`

  Purpose           Local                   Cloud
  ----------------- ----------------------- --------------------------
  Text generation   Ollama                  Groq
  Embeddings        Hugging Face / Ollama   Supported embedding API
  Reranking         Local cross-encoder     Optional hosted reranker

Keep the embedding model consistent for a given knowledge-base index.
Changing it requires re-embedding existing chunks.

### 7.3 Model selection

Allow users to configure models independently for:

-   Content generation.
-   Research and planning.
-   Evaluation and review.
-   Embedding generation.

Example configuration:

-   Generation: Ollama local model.
-   Review: Groq hosted model.
-   Embeddings: Local Hugging Face model.

### 7.4 Provider failure handling

Handle:

-   Connection timeouts.
-   Rate limits.
-   Invalid credentials.
-   Provider unavailability.
-   Model not found.
-   Malformed responses.
-   Token limits.

Use bounded retries with exponential backoff for transient errors.

Do not automatically send private local content to a cloud provider when
local inference fails. Fallback must respect explicit privacy and
data-transfer settings.

------------------------------------------------------------------------

## 8. RAG Pipeline

### 8.1 Document ingestion

``` mermaid
flowchart TD
    A[Upload Document] --> B[Validate File]
    B --> C[Store Original File]
    C --> D[Create Ingestion Job]
    D --> E[Extract Text]
    E --> F[Normalize Text]
    F --> G[Split into Chunks]
    G --> H[Generate Embeddings]
    H --> I[Store Chunks and Vectors]
    I --> J[Update Document Status]
    J --> K[Knowledge Base Ready]
```

Initial supported formats:

-   PDF
-   Markdown
-   TXT

File validation should include:

-   MIME type validation.
-   File size limits.
-   Filename sanitization.
-   Malicious file protection.

Start with recursive character splitting, configurable chunk size and
overlap, and metadata preservation. Evaluate chunking choices rather
than assuming one configuration is optimal.

### 8.2 Checksum-based re-indexing

Grounded already has checksum-based re-indexing. Extend it as follows:

1.  Calculate the uploaded file's SHA-256 checksum.
2.  Compare it with the existing document version.
3.  If unchanged, skip ingestion.
4.  If changed, create a new document version.
5.  Process the new version asynchronously.
6.  Keep the previous index available until the new index is complete.
7.  Switch the active version only after successful processing.

This prevents failed ingestion from leaving a document partially
indexed.

### 8.3 Retrieval pipeline

``` mermaid
flowchart TD
    A[User Query] --> B[Query Normalization]
    B --> C[Generate Query Embedding]
    C --> D[PgVector Similarity Search]
    B --> E[Keyword Search]
    D --> F[Merge Results]
    E --> F
    F --> G[Metadata Filtering]
    G --> H[Optional Reranking]
    H --> I[Top-K Context Selection]
    I --> J[Context Construction]
    J --> K[LLM]
    K --> L[Answer with Citations]
```

Implement vector retrieval first, then add PostgreSQL full-text search
for hybrid retrieval.

Do not introduce a reranker immediately. Establish a baseline using
recall@k and citation evaluation first.

### 8.4 Citation architecture

Each retrieved chunk should retain:

-   Document ID.
-   Document version ID.
-   Chunk ID.
-   Original filename.
-   Page or section metadata, if available.

Store the references associated with each generated article section.

Validate that cited chunk IDs actually belong to the retrieved context.
Do not assume an LLM-generated citation is valid merely because it looks
plausible.

For stronger verification, add a stage that checks whether factual
claims are supported by their cited evidence.

------------------------------------------------------------------------

## 9. AI Generation Workflow

Preserve the existing six-stage pipeline, but formalize its state and
persistence.

``` mermaid
flowchart TD
    A[Generation Request] --> B[Validate Configuration]
    B --> C[Research]
    C --> D[Retrieve Knowledge]
    D --> E[Generate Outline]
    E --> F[Generate Sections]
    F --> G[Grounding and Citation Check]
    G --> H{Quality Passed?}
    H -->|No| I[Identify Weak Sections]
    I --> J[Bounded Section Rewrite]
    J --> G
    H -->|Yes| K[Editorial Review]
    K --> L{Review Passed?}
    L -->|No| I
    L -->|Yes| M[Generate Publishing Artifacts]
    M --> N[Save Article Version]
    N --> O[Completed]
```

  Stage        Input                           Output
  ------------ ------------------------------- -----------------------
  Research     Topic and knowledge base        Research context
  Retrieval    Research query                  Ranked source chunks
  Planning     Research context                Article outline
  Writing      Outline and retrieved context   Article sections
  Validation   Sections and citations          Quality report
  Review       Quality report and sections     Revision instructions
  Publishing   Approved article                HTML, Markdown, JSON

Use LangGraph for stateful execution, conditional transitions, and
targeted regeneration.

Example workflow state:

``` python
class GenerationState(TypedDict):
    job_id: str
    topic: str
    workspace_id: str

    knowledge_base_ids: list[str]

    research_context: list[dict]
    retrieved_chunks: list[dict]

    outline: dict
    sections: list[dict]

    citations: list[dict]
    quality_report: dict

    retry_count: int
    failed_sections: list[str]

    final_article: dict
```

Use structured outputs for outlines, sections, and quality reports
instead of relying on free-form responses.

Persist every stage's output. If publishing fails, research, retrieval,
and writing should not need to run again. Make stage execution
idempotent.

------------------------------------------------------------------------

## 10. Vue Frontend Architecture

Use Vue 3, TypeScript, Composition API, Pinia, Vue Router, and Tailwind
CSS.

### 10.1 Application pages

#### Dashboard

-   Recent articles.
-   Active generation jobs.
-   Knowledge-base statistics.
-   Recent activity.

#### Workspace and Blog Management

-   Create workspaces.
-   Manage blogs.
-   Manage workspace members.
-   Configure blog settings.

#### Knowledge Base

-   Upload documents.
-   View ingestion status.
-   Search indexed documents.
-   Delete and re-index documents.

#### AI Content Studio

-   Topic and writing preferences.
-   Knowledge-base selection.
-   Model selection.
-   Article outline preview.
-   Live generation progress.
-   Citation inspection.

#### Article Management

-   Drafts.
-   Published articles.
-   Version history.
-   Editing and publishing.

#### AI Configuration and Evaluation

-   Local/cloud provider configuration.
-   Model selection.
-   Generation history.
-   Evaluation metrics.
-   Token and latency tracking.

### 10.2 Frontend structure

``` text
frontend/src/
├── components/
│   ├── common/
│   ├── dashboard/
│   ├── workspace/
│   ├── knowledge/
│   ├── editor/
│   ├── generation/
│   └── analytics/
│
├── pages/
│   ├── auth/
│   ├── dashboard/
│   ├── workspaces/
│   ├── knowledge-base/
│   ├── content-studio/
│   ├── articles/
│   ├── settings/
│   └── evaluations/
│
├── stores/
│   ├── auth.ts
│   ├── workspace.ts
│   ├── knowledge.ts
│   ├── generation.ts
│   └── articles.ts
│
├── services/
│   ├── api.ts
│   ├── auth.service.ts
│   ├── document.service.ts
│   ├── generation.service.ts
│   └── article.service.ts
│
├── composables/
│   ├── useGeneration.ts
│   ├── useDocuments.ts
│   └── useSSE.ts
│
├── types/
└── router/
```

### Frontend engineering decisions

-   Use Pinia for shared state, not every temporary form field.
-   Use Vue Router navigation guards for protected routes.
-   Use a centralized Axios client with consistent error handling.
-   Use SSE for generation progress.
-   Use optimistic updates only where rollback is straightforward.
-   Use TipTap or another suitable rich-text editor.
-   Preserve drafts through autosave and versioned backend persistence.

------------------------------------------------------------------------

## 11. Background Job Architecture

LLM generation and document ingestion should not run as ordinary
long-lived HTTP requests.

### Job lifecycle

``` mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> COMPLETED
    RUNNING --> RETRYING
    RETRYING --> RUNNING
    RETRYING --> FAILED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    QUEUED --> CANCELLED
```

Recommended job types:

-   DOCUMENT_INGESTION
-   DOCUMENT_REINDEXING
-   ARTICLE_GENERATION
-   ARTICLE_REGENERATION
-   ARTICLE_EVALUATION
-   ARTIFACT_EXPORT

### Reliability requirements

1.  Every job has a unique ID.
2.  Every job is persisted in PostgreSQL.
3.  Every job has a retry policy.
4.  Every job is safe against duplicate execution.
5.  Every stage persists its output.
6.  Failed jobs preserve error details.
7.  Users can cancel eligible jobs.
8.  Workers recover jobs that remain stuck after a crash.

Celery and PostgreSQL do not automatically provide exactly-once
execution. Design for at-least-once task delivery and idempotent
handlers.

Use explicit status transitions and transaction boundaries. Start with
one worker queue; separate ingestion, generation, and evaluation queues
later if workload requires it.

**Do not migrate to Celery solely to use Celery.** First audit the
existing Come-Blog job implementation. Retain it if it already provides
the necessary persistence, recovery, retry, and concurrency guarantees.

------------------------------------------------------------------------

## 12. Security Architecture

  Area               Implementation
  ------------------ -----------------------------------------------------------
  Authentication     JWT access tokens and refresh sessions
  Authorization      Workspace-level RBAC
  Passwords          Argon2id hashing
  API keys           Encrypted server-side storage
  File uploads       MIME validation, size limits, safe filenames
  Database           Workspace-scoped access checks
  Secrets            Environment variables and encrypted credentials
  Network            HTTPS in deployed environments
  Rate limiting      Per-user and per-endpoint limits
  Input validation   Pydantic schemas
  Logging            Never log tokens, API keys, or sensitive document content

### RAG security

Every retrieval operation must enforce workspace and knowledge-base
authorization in the database query itself. Never rely on an LLM prompt
to enforce access control.

Treat uploaded document content as untrusted data, not instructions.
Protect against prompt injection and do not allow retrieved content to
authorize arbitrary tool execution.

### Local inference networking

If the backend is deployed in the cloud, `localhost:11434` refers to the
backend container, not the user's computer.

Support two configurations:

-   **Self-hosted mode:** Backend and Ollama run in the user's local
    environment.
-   **Hosted mode:** Backend connects to a reachable Ollama instance or
    cloud provider.

Do not expose Ollama management endpoints directly to the public
internet without access controls.

------------------------------------------------------------------------

## 13. Testing Strategy

  Testing type        What to test
  ------------------- --------------------------------------------------
  Unit tests          Services, chunking, retrieval, provider adapters
  Integration tests   PostgreSQL, PgVector, Redis, storage
  API tests           Authentication, authorization, validation
  Workflow tests      LangGraph transitions and retries
  RAG evaluation      Recall@K, citation precision, groundedness
  Frontend tests      Vue components and Pinia stores
  End-to-end tests    Upload → generate → edit → publish
  Failure tests       Provider timeout, worker crash, duplicate job

### Essential test scenarios

1.  Uploading the same document twice should not create duplicate
    indexed content.
2.  Re-indexing should not expose an incomplete index.
3.  A user must not retrieve another workspace's documents.
4.  Failed generation should preserve completed stages.
5.  Duplicate task delivery must not create duplicate article versions.
6.  Provider timeout must not silently expose private data to another
    provider.
7.  Cancelling a job should prevent further eligible stages from
    running.
8.  A citation referring to a non-retrieved chunk must be rejected.

------------------------------------------------------------------------

## 14. Observability and Performance

### Application metrics

-   API request latency.
-   Error rates.
-   Active users.
-   Database query latency.
-   Redis queue depth.

### AI metrics

-   Retrieval latency.
-   Embedding generation time.
-   LLM inference latency.
-   Token consumption.
-   Provider failures.
-   P50/P95 generation duration.
-   Citation validation failures.

### Background processing metrics

-   Jobs queued.
-   Jobs completed.
-   Jobs failed.
-   Retry count.
-   Average queue wait time.
-   Worker utilization.

Use structured JSON logs with correlation IDs connecting an API request
to its job, generation run, and workflow stages.

Start with Prometheus metrics and structured logs. Add distributed
tracing later.

------------------------------------------------------------------------

## 15. Implementation Roadmap

Estimated duration: **8--10 weeks**, assuming consistent development
time.

### Phase 1 --- Foundation and project setup (Week 1)

-   Audit existing repository.
-   Establish backend and frontend structure.
-   Set up FastAPI, Vue 3, and TypeScript.
-   Configure PostgreSQL, PgVector, and Redis.
-   Set up Docker Compose.
-   Configure SQLAlchemy and Alembic.
-   Add health checks and structured logging.

**Deliverable:** Application infrastructure running locally.

### Phase 2 --- Authentication and workspace management (Week 2)

-   User registration and login.
-   Access and refresh token management.
-   Workspace CRUD.
-   Workspace membership and RBAC.
-   Blog CRUD.
-   Vue authentication and dashboard.

**Deliverable:** Functioning multi-user workspace application.

### Phase 3 --- Document management and RAG (Weeks 3--4)

-   Document uploads.
-   PDF, Markdown, and TXT parsing.
-   Chunking and embedding generation.
-   PgVector storage.
-   Checksum-based re-indexing.
-   Semantic retrieval.
-   Source metadata and citation mapping.
-   Knowledge-base frontend.

**Deliverable:** Users can upload documents and retrieve relevant
knowledge.

### Phase 4 --- Hybrid AI provider integration (Week 5)

-   Provider abstraction interfaces.
-   Ollama integration.
-   Groq integration.
-   Embedding provider abstraction.
-   Provider configuration management.
-   Connection testing and failure handling.

**Deliverable:** Users can configure local and cloud models
independently.

### Phase 5 --- Generation pipeline (Weeks 6--7)

-   Integrate RAG with existing generation pipeline.
-   Implement LangGraph workflow.
-   Section-level generation.
-   Citation validation.
-   Bounded rewrite loops.
-   Asynchronous generation jobs.
-   SSE progress updates.

**Deliverable:** Complete knowledge-grounded article generation.

### Phase 6 --- Content management and evaluation (Week 8)

-   Article editor.
-   Draft management.
-   Article versioning.
-   HTML and Markdown export.
-   Citation viewer.
-   Evaluation datasets and reports.

**Deliverable:** Complete AI publishing workflow.

### Phase 7 --- Reliability and deployment (Weeks 9--10)

-   Unit and integration tests.
-   Frontend tests.
-   Worker failure recovery.
-   Security hardening.
-   Prometheus metrics.
-   Dockerized deployment.
-   Documentation and demonstration.

**Deliverable:** Tested, deployable application.

------------------------------------------------------------------------

## 16. First Vertical Slice

Do not start by implementing every table and API independently.

Build one complete vertical slice first:

``` mermaid
flowchart TD
    A[User Registration] --> B[Create Workspace]
    B --> C[Create Knowledge Base]
    C --> D[Upload PDF]
    D --> E[Background Ingestion]
    E --> F[Store PgVector Embeddings]
    F --> G[Search Documents]
    G --> H[Generate Article]
    H --> I[View Citations]
    I --> J[Save Article]
```

Once this works end-to-end, expand the system. This prevents the project
from becoming a collection of disconnected APIs.

------------------------------------------------------------------------

## 17. Features to Postpone

  -----------------------------------------------------------------------
  Feature                             Reason to postpone
  ----------------------------------- -----------------------------------
  Real-time collaborative editing     Adds concurrency and
                                      conflict-resolution complexity

  Multi-agent autonomous research     Hard to evaluate and debug

  Complex agent tool calling          Not necessary for the core product

  Kubernetes deployment               Docker Compose is sufficient
                                      initially

  Microservices architecture          Unnecessary operational overhead

  Subscription and billing            Not core to the engineering
                                      objective

  Public marketplace                  Not needed for initial product
                                      validation

  Advanced reranking                  Establish baseline retrieval
                                      quality first
  -----------------------------------------------------------------------

Build a coherent, complete product rather than an enormous collection of
features.

------------------------------------------------------------------------

## 18. Final Repository and Deployment Architecture

``` text
Come-Blog/
├── frontend/
├── backend/
├── infrastructure/
│   ├── docker/
│   ├── monitoring/
│   └── scripts/
│
├── docs/
│   ├── architecture/
│   │   ├── system-design.md
│   │   ├── database-design.md
│   │   └── rag-pipeline.md
│   │
│   ├── api/
│   ├── decisions/
│   └── screenshots/
│
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

Initial deployment components:

-   Vue frontend container.
-   FastAPI backend container.
-   Celery worker container.
-   PostgreSQL with PgVector.
-   Redis.
-   Optional Ollama container/profile.

Keep uploaded files in persistent storage or object storage, not
directly inside PostgreSQL.

For cloud deployment, make Ollama optional. A cloud-only deployment
should work using configured cloud providers.

------------------------------------------------------------------------

## 19. Architecture Decision Records (ADRs)

Create `docs/decisions/` and document important architectural decisions.

  ADR       Decision
  --------- -----------------------------------------------------
  ADR-001   Modular monolith instead of microservices
  ADR-002   PostgreSQL + PgVector instead of separate vector DB
  ADR-003   Background job architecture and broker selection
  ADR-004   Provider abstraction for local and cloud LLMs
  ADR-005   LangGraph for stateful generation orchestration
  ADR-006   Immutable article version history
  ADR-007   Workspace-level authorization
  ADR-008   Versioned document ingestion and indexing

Each ADR should contain:

-   Context and problem.
-   Alternatives considered.
-   Chosen solution.
-   Trade-offs.
-   Consequences.

These records will provide useful material for system design and
engineering interviews.

------------------------------------------------------------------------

## 20. Migration Plan: Preserve Existing Come-Blog

Do not immediately rewrite the repository.

Audit the existing implementation and classify its components:

  Existing component       Recommended action
  ------------------------ -----------------------------------------
  Six-stage LLM pipeline   Preserve and refactor
  Bounded rewrite loops    Preserve and improve
  Ollama integration       Move behind provider abstraction
  FastAPI endpoints        Refactor into domain modules
  Background job queue     Preserve initially; improve reliability
  Streamlit frontend       Replace with Vue 3
  Publishing artifacts     Preserve and expand
  Grounded retrieval       Integrate into knowledge module
  Grounded evaluation      Integrate into evaluation module

The migration should be incremental. Keep existing working behavior
while adding new capabilities behind clear interfaces.

------------------------------------------------------------------------

## 21. Immediate Development Checklist

-   [ ] Audit the existing Come-Blog repository and identify reusable
    components.
-   [ ] Map existing endpoints and generation pipeline stages.
-   [ ] Finalize database entities and relationships.
-   [ ] Set up Vue 3 + TypeScript frontend.
-   [ ] Set up PostgreSQL + PgVector + Alembic.
-   [ ] Implement authentication and workspace authorization.
-   [ ] Integrate Grounded's document ingestion and retrieval.
-   [ ] Implement local/cloud provider abstraction.
-   [ ] Connect RAG to the six-stage generation pipeline.
-   [ ] Build article editor, versioning, and publishing.
-   [ ] Implement evaluation and automated tests.
-   [ ] Dockerize and document the application.

------------------------------------------------------------------------

## 22. Resume and Interview Positioning

The intended two-project portfolio should have complementary strengths:

  -----------------------------------------------------------------------
  Project                             What it demonstrates
  ----------------------------------- -----------------------------------
  Come-Blog                           Full-stack AI engineering, RAG,
                                      orchestration, asynchronous
                                      processing

  Java full-stack project             Core backend engineering,
                                      transactions, security, database
                                      design, APIs
  -----------------------------------------------------------------------

Come-Blog should eventually give you concrete engineering decisions to
discuss:

-   Why PgVector instead of a separate vector database?
-   How does chunking affect retrieval quality?
-   How do you prevent cross-workspace data leakage?
-   How do you manage embedding model changes?
-   How do you handle asynchronous job execution?
-   How does provider abstraction work?
-   How do you persist workflow state?
-   How do you measure retrieval and generation quality?

Only claim features and performance results that you have actually
implemented and measured.

------------------------------------------------------------------------

## 23. Final Engineering Priorities

The project should be developed in this order:

1.  **Reliability before complexity:** Make ingestion and generation
    recoverable.
2.  **Security before collaboration:** Enforce workspace isolation from
    the beginning.
3.  **Evaluation before optimization:** Measure retrieval quality before
    adding sophisticated reranking.
4.  **Modular design before microservices:** Keep the system
    understandable and maintainable.
5.  **End-to-end functionality before feature breadth:** Complete the
    document-to-published-article workflow first.
6.  **Preserve working code:** Refactor the existing Come-Blog and
    Grounded implementations rather than rewriting them without reason.

The end goal is one coherent product that demonstrates full-stack
software engineering, backend design, data management, distributed job
processing, and practical AI engineering---not merely an AI wrapper
around an LLM.
