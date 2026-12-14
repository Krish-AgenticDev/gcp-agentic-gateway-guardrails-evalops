"""Dual-mode Eventarc webhook and CLI bulk ingestion pipeline indexing chunks into GCS and Qdrant."""

import argparse
import json
import os
from pathlib import Path
import tempfile
import uuid

from fastapi import BackgroundTasks, FastAPI, Request
from google.cloud import storage
import logfire
from qdrant_client import QdrantClient
from qdrant_client.http import models

from platform_core.ingestion_worker.chunk_strategy import ParagraphChunker
from platform_core.ingestion_worker.extractors.docai_pdf import DocumentAiPdfExtractor
from platform_core.ingestion_worker.extractors.markup_html import HtmlMarkupExtractor
from platform_core.ingestion_worker.extractors.office_docs import OfficeBundleExtractor
from platform_core.ingestion_worker.extractors.plain_text import PlainTextExtractor
from platform_core.retrieval.vertex_embedder import VertexTextEmbedder
from platform_core.settings_loader import PlatformConfig, load_platform_config


class IngestionOrchestrator:
    """Parses multi-format artifacts, persists processed JSON to archive GCS, and indexes vectors."""

    def __init__(self, cfg: PlatformConfig) -> None:
        self._cfg = cfg
        self._gcs = storage.Client(project=cfg.gcp_project)
        self._qdrant = QdrantClient(url=cfg.qdrant_endpoint, api_key=cfg.qdrant_token)
        self._embedder = VertexTextEmbedder(cfg)
        self._chunker = ParagraphChunker(max_chars=1500)
        self._pdf_reader = DocumentAiPdfExtractor(cfg)
        self._html_reader = HtmlMarkupExtractor()
        self._office_reader = OfficeBundleExtractor()
        self._txt_reader = PlainTextExtractor()

    def ensure_vector_collection(self, reset_first: bool = False) -> None:
        """Ensure Qdrant collection exists with 768-dim cosine metric; optionally wipe on CLI runs."""
        if reset_first and self._qdrant.collection_exists(self._cfg.qdrant_collection):
            self._qdrant.delete_collection(self._cfg.qdrant_collection)
        if not self._qdrant.collection_exists(self._cfg.qdrant_collection):
            self._qdrant.create_collection(
                collection_name=self._cfg.qdrant_collection,
                vectors_config=models.VectorParams(size=768, distance=models.Distance.COSINE),
            )

    def _upload_blob(self, content: object, gcs_bucket_id: str, object_key: str, json_mode: bool = False) -> None:
        gcs_bucket = self._gcs.bucket(gcs_bucket_id)
        gcs_object = gcs_bucket.blob(object_key)
        if json_mode:
            gcs_object.upload_from_string(json.dumps(content), content_type="application/json")
        else:
            gcs_object.upload_from_filename(str(content))

    def _extract_by_suffix(self, local_path: str) -> str:
        file_suffix = Path(local_path).suffix.lower()
        if file_suffix == ".pdf":
            return self._pdf_reader.extract_text(local_path)
        if file_suffix in {".html", ".htm"}:
            return self._html_reader.extract_text(local_path)
        if file_suffix in {".txt", ".md"}:
            return self._txt_reader.extract_text(local_path)
        if file_suffix in {".docx", ".pptx"}:
            return self._office_reader.extract_text(local_path)
        logfire.warning("Skipping unsupported ingestion format", file=local_path)
        return ""

    def ingest_local_artifact(
        self,
        local_path: str,
        artifact_name: str,
        corpus_tier: str,
        already_in_landing_bucket: bool = False,
    ) -> None:
        """Run extract -> chunk -> archive -> embed -> Qdrant upsert for one document."""
        self.ensure_vector_collection()
        landing_key = f"{corpus_tier}/{artifact_name}"
        if not already_in_landing_bucket:
            self._upload_blob(local_path, self._cfg.landing_bucket, landing_key, json_mode=False)

        extracted_text = self._extract_by_suffix(local_path)
        text_slices = self._chunker.split_document(extracted_text)
        if not text_slices:
            return

        archive_record = {"filename": artifact_name, "corpus_tier": corpus_tier, "chunks": text_slices}
        self._upload_blob(archive_record, self._cfg.archive_bucket, f"{landing_key}.json", json_mode=True)

        vectors = self._embedder.embed_collection(text_slices)
        records = [
            models.PointStruct(
                id=str(uuid.uuid4()),
                vector=vec,
                payload={
                    "text": slice_text,
                    "source": artifact_name,
                    "corpus_tier": corpus_tier,
                    "landing_uri": f"gs://{self._cfg.landing_bucket}/{landing_key}",
                },
            )
            for slice_text, vec in zip(text_slices, vectors)
        ]
        self._qdrant.upsert(collection_name=self._cfg.qdrant_collection, points=records)
        logfire.info("Indexed document chunks into Qdrant", artifact=artifact_name, count=len(records))

    def ingest_from_gcs_event(self, source_bucket: str, object_key: str) -> None:
        """Download object triggered by Eventarc into a scratch file without writing back to landing GCS."""
        segments = object_key.split("/")
        corpus_tier = segments[0] if len(segments) > 1 else "general"
        artifact_name = segments[-1]
        suffix = Path(artifact_name).suffix or ".bin"

        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp_file:
            scratch_path = tmp_file.name

        try:
            self._gcs.bucket(source_bucket).blob(object_key).download_to_filename(scratch_path)
            self.ingest_local_artifact(
                local_path=scratch_path,
                artifact_name=artifact_name,
                corpus_tier=corpus_tier,
                already_in_landing_bucket=True,
            )
        finally:
            if os.path.exists(scratch_path):
                os.unlink(scratch_path)


def create_worker_api() -> FastAPI:
    """Construct the Cloud Run Eventarc listener web service."""
    logfire.configure(service_name="eventarc-ingestion-worker")
    cfg = load_platform_config()
    orchestrator = IngestionOrchestrator(cfg)
    worker_svc = FastAPI(title="Eventarc Knowledge Ingestion Worker", version="2.0.0")

    @worker_svc.get("/healthz")
    def readiness() -> dict[str, str]:
        return {"status": "ready", "worker": "eventarc-ingestion"}

    @worker_svc.post("/v1/events/ingest")
    async def handle_storage_event(req: Request, tasks: BackgroundTasks) -> dict[str, str]:
        envelope = await req.json()
        event_data = envelope.get("data", envelope)
        source_bucket = event_data.get("bucket")
        object_key = event_data.get("name")
        if not source_bucket or not object_key:
            return {"status": "ignored", "reason": "missing bucket or object key"}

        tasks.add_task(orchestrator.ingest_from_gcs_event, source_bucket, object_key)
        return {"status": "accepted", "object": object_key}

    return worker_svc


worker_api = create_worker_api()


def run_cli_batch() -> None:
    """Command-line bulk upload and indexing utility."""
    cli = argparse.ArgumentParser(description="Ingest local knowledge corpus into GCS + Qdrant.")
    cli.add_argument("source_dir", help="Directory containing subdirectories or files to index.")
    cli.add_argument("--wipe", action="store_true", help="Recreate Qdrant vector collection first.")
    args = cli.parse_args()

    cfg = load_platform_config()
    orchestrator = IngestionOrchestrator(cfg)
    orchestrator.ensure_vector_collection(reset_first=args.wipe)

    root = Path(args.source_dir)
    for file_path in sorted(root.rglob("*")):
        if not file_path.is_file():
            continue
        tier = "curated" if "curated" in str(file_path).lower() else "noisy" if "noisy" in str(file_path).lower() else "general"
        orchestrator.ingest_local_artifact(str(file_path), file_path.name, tier, already_in_landing_bucket=False)


if __name__ == "__main__":
    run_cli_batch()
