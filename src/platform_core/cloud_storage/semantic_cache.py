"""Redis Memorystore semantic vector cache returning sub-100ms hits for near-duplicate queries."""

import hashlib
import json
from typing import Any

import logfire
import numpy as np

from platform_core.retrieval.vertex_embedder import VertexTextEmbedder
from platform_core.settings_loader import PlatformConfig


class MemorystoreSemanticCache:
    """Embeds prompts with Vertex AI and scans Redis entries using cosine vector distance."""

    CACHE_NAMESPACE = "rag_sem_vec:"

    def __init__(self, cfg: PlatformConfig, embedder: VertexTextEmbedder) -> None:
        self._cfg = cfg
        self._embedder = embedder
        self._redis_conn: Any = None

    def _connect(self) -> Any:
        if self._redis_conn is not None:
            return self._redis_conn
        import redis

        self._redis_conn = redis.Redis(
            host=self._cfg.cache_redis_host,
            port=self._cfg.cache_redis_port,
            socket_connect_timeout=2,
            socket_timeout=2,
            decode_responses=False,
        )
        return self._redis_conn

    @staticmethod
    def _compute_cosine_distance(vec_left: list[float], vec_right: list[float]) -> float:
        arr_a = np.asarray(vec_left, dtype=np.float32)
        arr_b = np.asarray(vec_right, dtype=np.float32)
        denom = float(np.linalg.norm(arr_a) * np.linalg.norm(arr_b))
        if denom == 0.0:
            return 1.0
        return float(1.0 - (np.dot(arr_a, arr_b) / denom))

    def lookup_similar_answer(self, prompt_text: str) -> str | None:
        """Return previously synthesized answer when cosine distance falls below threshold."""
        if not self._cfg.enable_semantic_cache:
            return None

        try:
            conn = self._connect()
            probe_vec = self._embedder.embed_single(prompt_text)

            for cache_key in conn.scan_iter(f"{self.CACHE_NAMESPACE}*"):
                raw_blob = conn.get(cache_key)
                if raw_blob is None:
                    continue
                record = json.loads(raw_blob)
                distance = self._compute_cosine_distance(probe_vec, record["vector"])
                if distance < self._cfg.semantic_similarity_cutoff:
                    logfire.info("Semantic cache matched", cosine_distance=round(distance, 4))
                    return str(record["answer"])
        except Exception as exc:
            logfire.warning(f"Semantic cache read bypassed cleanly: {exc}")

        return None

    def record_answer(self, prompt_text: str, answer_text: str) -> None:
        """Store prompt vector and synthesized answer under configurable TTL."""
        if not self._cfg.enable_semantic_cache or not answer_text:
            return

        try:
            conn = self._connect()
            vector = self._embedder.embed_single(prompt_text)
            cache_entry = {
                "prompt": prompt_text,
                "answer": answer_text,
                "vector": vector,
            }
            digest_key = f"{self.CACHE_NAMESPACE}{hashlib.sha256(prompt_text.encode('utf-8')).hexdigest()}"
            conn.set(digest_key, json.dumps(cache_entry), ex=self._cfg.cache_ttl_sec)
        except Exception as exc:
            logfire.warning(f"Semantic cache write bypassed cleanly: {exc}")
