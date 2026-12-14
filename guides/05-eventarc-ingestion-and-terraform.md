# 05 — Eventarc Ingestion & Terraform Infrastructure

[`worker_app.py`](../src/platform_core/ingestion_worker/worker_app.py) guarantees loop-free asynchronous indexing on Cloud Run:

1. Uploads arrive in the GCS landing bucket (`landing_documents`), emitting `google.cloud.storage.object.v1.finalized`.
2. Eventarc pushes the cloud event to `POST /v1/events/ingest` with ingress locked to `INGRESS_TRAFFIC_INTERNAL_ONLY`.
3. Processed JSON chunks are written strictly to the separate archive bucket (`processed_documents`), preventing feedback loops, before Vertex AI vectors are upserted to Qdrant.
4. All supporting IAM roles, Pub/Sub grants, Eventarc service-agent sleeps, VPC peering, SQL, Redis, and Cloud Run services live declaratively in [`infra_terraform/`](../infra_terraform/eventarc_pipeline.tf).
