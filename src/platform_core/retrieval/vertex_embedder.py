"""Vertex AI `text-embedding-004` batch and single-query vectorization client."""

import vertexai
from vertexai.language_models import TextEmbeddingModel

from platform_core.settings_loader import PlatformConfig


class VertexTextEmbedder:
    """Lazy-initialized Vertex AI text embedding wrapper with bounded batch slicing."""

    CHUNK_BATCH_SIZE = 50

    def __init__(self, cfg: PlatformConfig) -> None:
        self._cfg = cfg
        self._model_handle: TextEmbeddingModel | None = None

    def _ensure_model(self) -> TextEmbeddingModel:
        if self._model_handle is None:
            vertexai.init(project=self._cfg.gcp_project, location=self._cfg.gcp_region)
            self._model_handle = TextEmbeddingModel.from_pretrained("text-embedding-004")
        return self._model_handle

    def embed_single(self, text_query: str) -> list[float]:
        """Compute a 768-dimension embedding vector for one query string."""
        handle = self._ensure_model()
        vectors = handle.get_embeddings([text_query])
        return list(vectors[0].values)

    def embed_collection(self, text_items: list[str]) -> list[list[float]]:
        """Encode multiple chunks in fixed batches respecting Vertex AI request bounds."""
        handle = self._ensure_model()
        output_vectors: list[list[float]] = []
        for start_idx in range(0, len(text_items), self.CHUNK_BATCH_SIZE):
            window = text_items[start_idx : start_idx + self.CHUNK_BATCH_SIZE]
            batch_vectors = handle.get_embeddings(window)
            output_vectors.extend(list(item.values) for item in batch_vectors)
        return output_vectors
