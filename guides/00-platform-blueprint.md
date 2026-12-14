# 00 — Platform Blueprint

`gcp-agentic-gateway-guardrails-evalops` separates conversational AI orchestration into four independently deployable Cloud Run microservices linked by Terraform-managed GCP infrastructure:

1. **Orchestrator Service (`orchestrator_api`)**: Three-gate request pipeline (NeMo Guardrails → Redis Semantic Cache → LangGraph + Portkey Gateway).
2. **Eventarc Ingestion Worker (`worker_api`)**: Asynchronous document extractor and indexer reacting automatically to landing bucket uploads (`google.cloud.storage.object.v1.finalized`).
3. **EvalOps Workbench (`dashboard_app.py`)**: Dedicated evaluation suite computing RAGAS metrics, Jaccard routing scores, and guardrail confusion matrices without adding PyTorch bloat to production serving images.
4. **Interactive Console (`chat_portal.py`)**: Thin conversational UI rendering thought traces, cache-hit badges, and source chunks.
