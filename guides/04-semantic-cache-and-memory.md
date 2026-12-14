# 04 — Semantic Vector Cache & Checkpointed Memory

- **Gate 2 Semantic Cache (`MemorystoreSemanticCache`)**: Embeds queries via Vertex AI `text-embedding-004` (`768` dimensions) and compares cosine distances against Redis entries (`CACHE_NAMESPACE = "rag_sem_vec:"`), serving semantically identical queries (`distance < 0.15`) in milliseconds while degrading gracefully if Redis is offline.
- **Stateful Graph Persistence (`CloudSqlCheckpointPool`)**: Binds LangGraph `PostgresSaver` to Cloud SQL Postgres 15 over `/cloudsql/...` sockets in production, falling back seamlessly to `MemorySaver` in local development (`EPHEMERAL_MEMORY_MODE=true`).
