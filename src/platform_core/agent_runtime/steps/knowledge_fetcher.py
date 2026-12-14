"""Retrieval step uniting Qdrant candidate search with FlashRank ONNX cross-encoder scoring."""

from typing import Any

import logfire

from platform_core.agent_runtime.graph_state import ConversationGraphState
from platform_core.retrieval.cross_reranker import OnnxCrossReranker
from platform_core.retrieval.qdrant_store import QdrantKnowledgeRepository


class KnowledgeFetcherStep:
    """Fetches coarse vector matches and refines them with local ONNX reranking."""

    def __init__(
        self,
        vector_repo: QdrantKnowledgeRepository,
        reranker: OnnxCrossReranker,
    ) -> None:
        self._vector_repo = vector_repo
        self._reranker = reranker

    def __call__(self, graph_state: ConversationGraphState) -> dict[str, Any]:
        """Run 15-way vector lookup followed by top-5 cross-encoder prioritization."""
        search_term = graph_state.get("active_search_term", "")

        with logfire.span("Knowledge Fetcher Step", search_term=search_term):
            raw_hits = self._vector_repo.fetch_candidates(search_term, top_k=15)
            candidate_texts = [item["passage_text"] for item in raw_hits if item.get("passage_text")]
            ranked_texts = self._reranker.prioritize_passages(search_term, candidate_texts, keep_top=5)
            formatted_passages = [f"EVIDENCE: {snippet}" for snippet in ranked_texts]

        return {
            "retrieved_contexts": formatted_passages,
            "stage_status": f"Selected {len(formatted_passages)} grounded context passages.",
            "execution_trace": [*graph_state.get("execution_trace", []), "Evidence Ranked"],
        }
