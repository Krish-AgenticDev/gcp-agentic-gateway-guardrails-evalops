"""Eventarc-triggered document ingestion microservice and multi-format extractors."""

from platform_core.ingestion_worker.chunk_strategy import ParagraphChunker

__all__ = ["ParagraphChunker"]
