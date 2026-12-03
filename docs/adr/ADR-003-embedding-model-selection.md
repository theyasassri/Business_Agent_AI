# ADR-003: Local Multilingual Embedding Model Selection

- **Status:** Accepted
- **Date:** 2026-12-02
- **Phase:** P0.1 / P0.4 / P1.1

## Context and Problem

The Business Memory layer (`PostgreSQL 16 + pgvector`) requires a fixed vector column dimension at schema migration time (`P0.4`) and must support semantic retrieval across English, Sinhala, and Tamil business content without incurring high per-token embedding API costs during development and early pilots.

## Decision

Use local embeddings initially via `sentence-transformers` with the `intfloat/multilingual-e5-base` model (`EMBEDDING_PROVIDER=local`, `EMBEDDING_MODEL=intfloat/multilingual-e5-base`, `EMBEDDING_DIMENSION=768`). Implement embedding generation behind a reusable service that applies the model's required `query: ` and `passage: ` prefixes and allows switching to hosted embedding providers via configuration without redesigning the retrieval architecture.

## Alternatives Considered

1. **Hosted embedding APIs (e.g., OpenAI `text-embedding-3-*`, Voyage)**: zero local compute overhead, but adds recurring API cost, external network dependency, and data-residency considerations for client business notes.
2. **English-only local models (e.g., `all-MiniLM-L6-v2`)**: smaller and faster, but weak on Sinhala and Tamil text retrieval.

## Reasons for Selecting the Decision

- `intfloat/multilingual-e5-base` supports multilingual retrieval (including English, Sinhala, and Tamil) with a manageable `768`-dimensional vector size for `pgvector` HNSW indexing.
- Zero external API cost for embedding generation during development, testing, and early pilot usage.
- Keeps sensitive business memory text local during indexing.

## Consequences and Limitations

- Increases backend container/runtime memory and CPU/GPU footprint when loading the `sentence-transformers` model.
- Changing `EMBEDDING_DIMENSION` later (e.g., switching to a 1024-dim or 1536-dim hosted model) requires a database migration and re-indexing `memory_chunks`.
- Multilingual text embeddings do not provide speech-to-text (STT) or text-to-speech (TTS); voice capabilities must be evaluated and configured separately.

## Future Reconsideration Conditions

- Revisit if retrieval evaluation on representative English/Sinhala/Tamil queries shows insufficient recall, if hosted embeddings are needed to reduce backend RAM/startup time, or if scaling requires dedicated embedding inference workers.
