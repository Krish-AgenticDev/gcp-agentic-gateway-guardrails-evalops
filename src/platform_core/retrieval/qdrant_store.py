"""Qdrant Cloud semantic search repository returning scored document passages."""

from typing import Any

import logfire
from qdrant_client import QdrantClient

from platform_core.retrieval.vertex_embedder import VertexTextEmbedder
from platform_core.settings_loader import PlatformConfig


class QdrantKnowledgeRepository:
    """Queries Qdrant vector collections using Vertex AI dense embeddings."""

    def __init__(self, cfg: PlatformConfig, embedder: VertexTextEmbedder) -> None:
        self._cfg = cfg
        self._embedder = embedder
        self._qdrant = QdrantClient(
            url=cfg.qdrant_endpoint,
            api_key=cfg.qdrant_token,
        )

    def fetch_candidates(self, search_query: str, top_k: int = 8) -> list[dict[str, Any]]:
        """Embed `search_query` and retrieve top `top_k` candidate payloads from Qdrant."""
        try:
            dense_vec = self._embedder.embed_single(search_query)
            hit_batch = self._qdrant.query_points(
                collection_name=self._cfg.qdrant_collection,
                query=dense_vec,
                limit=top_k,
                with_payload=True,
            )
            passages: list[dict[str, Any]] = []
            for pt in hit_batch.points:
                point_meta = pt.payload or {}
                passages.append(
                    {
                        "passage_text": point_meta.get("text", ""),
                        "origin_file": point_meta.get("source", "unknown"),
                        "similarity": pt.score,
                    }
                )
            return passages
        except Exception as exc:
            logfire.error(f"Qdrant candidate lookup failed cleanly: {exc}")
            return []
