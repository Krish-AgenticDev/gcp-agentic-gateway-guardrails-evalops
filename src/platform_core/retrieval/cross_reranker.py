"""CPU-friendly ONNX cross-encoder reranker backed by FlashRank."""

import time

from flashrank import Ranker, RerankRequest
import logfire


class OnnxCrossReranker:
    """Re-scores coarse vector candidates locally using quantized MiniLM cross-encoding."""

    def __init__(self, cache_dir: str = "/tmp/flashrank_onnx") -> None:
        self._cache_dir = cache_dir
        self._ranker: Ranker | None = None

    def _get_engine(self) -> Ranker:
        if self._ranker is None:
            try:
                self._ranker = Ranker(cache_dir=self._cache_dir)
            except Exception:
                self._ranker = Ranker()
        return self._ranker

    def prioritize_passages(
        self,
        query_text: str,
        candidate_passages: list[str],
        keep_top: int = 5,
    ) -> list[str]:
        """Rank `candidate_passages` semantically and return up to `keep_top` ordered strings."""
        if not candidate_passages:
            return []

        t_start = time.perf_counter()
        try:
            engine = self._get_engine()
            indexed = [{"id": idx, "text": txt} for idx, txt in enumerate(candidate_passages)]
            scored = engine.rerank(RerankRequest(query=query_text, passages=indexed))
            top_texts = [entry["text"] for entry in scored[:keep_top]]
            elapsed_ms = (time.perf_counter() - t_start) * 1000.0
            logfire.info("Cross-encoder reranking finished", count=len(top_texts), elapsed_ms=round(elapsed_ms, 1))
            return top_texts
        except Exception as exc:
            logfire.warning(f"Cross-encoder reranker fell back to vector order: {exc}")
            return candidate_passages[:keep_top]
