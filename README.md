# GCP Agentic Gateway, Guardrails & EvalOps

An enterprise-grade multi-microservice **Agentic RAG Platform** deployed declaratively across four **Google Cloud Run v2** services via **Terraform**, uniting **NeMo Guardrails** input screening, **Portkey LLM Gateway** fault-tolerant routing, **Redis Memorystore** semantic vector caching, **LangGraph** PostgreSQL-checkpointed multi-step agents, **Eventarc + Document AI** ingestion, and automated **RAGAS EvalOps** quality assurance.

---

## Core Architectural Pillars: Guardrails · Gateway · EvalOps

| Pillar | Implementation | Operational Guarantee |
| --- | --- | --- |
| **1. Policy Guardrails (Gate 1)** | [`PolicyRailEnforcer`](src/platform_core/policy_rails/rail_enforcer.py) & Colang 1.0 flows | Intercepts jailbreaks, instruction overrides, and out-of-scope requests at low latency (`llama-3.1-8b-instant`) *before* vector search or flagship generation runs |
| **2. LLM Gateway (Control Plane)** | [`GatewayRoutingFactory`](src/platform_core/gateway/portkey_router.py) | Routes completions through Portkey with automatic active-passive failover (`70B` → `8B`), bounded `429`/`503` retries, response caching, and LangChain header drop-in |
| **3. Continuous EvalOps (QA Loop)** | [`evalops_suite/`](src/evalops_suite/dashboard_app.py) | Audits live API fidelity with 5 RAGAS metrics, deterministic Jaccard tool-routing scores, guardrail confusion matrices (`TP/TN/FP/FN`), and GCS historical regression archives |

---

## Multi-Service Mesh Topology

```mermaid
flowchart TB
    subgraph Frontends["Public Cloud Run Web Consoles"]
        Portal["Chat Console<br/>(src/chat_console/)"]
        EvalUI["EvalOps Workbench<br/>(src/evalops_suite/)"]
    end

    subgraph Orchestrator["Agentic Orchestrator - Cloud Run (Public)"]
        API["FastAPI POST /v1/ask"]
        Gate1{"Gate 1: NeMo Guardrails<br/>(PolicyRailEnforcer)"}
        Gate2{"Gate 2: Semantic Cache<br/>(Cosine Distance below 0.15)"}
        subgraph Graph["Gate 3: Cyclic LangGraph Runtime"]
            Intent["IntentRouterStep"]
            Fetch["KnowledgeFetcherStep<br/>(Qdrant + FlashRank ONNX)"]
            Synth["SynthesisActorStep<br/>(Portkey Gateway Client)"]
        end
        Checkpointer[("Cloud SQL Postgres 15<br/>(PostgresSaver Checkpoints)")]
    end

    subgraph DataInfra["Managed Data & Gateway Layer"]
        Redis[("Memorystore Redis<br/>(VPC Semantic Vectors)")]
        Qdrant[("Qdrant Vector DB")]
        Portkey["Portkey AI Gateway<br/>(70B Primary to 8B Failover)"]
        GCSArchive[("GCS Archive Bucket<br/>(JSON Chunks & Eval Reports)")]
    end

    subgraph AsyncIngest["Eventarc Ingestion - Cloud Run (Internal)"]
        Landing[("GCS Landing Bucket")] -->|"object.v1.finalized"| Trigger["Eventarc Trigger"]
        Trigger --> Worker["POST /v1/events/ingest"]
        Worker --> DocAI["Document AI + Vertex text-embedding-004"]
    end

    Portal -->|"JSON question + session_key"| API
    EvalUI -->|"Live probes + Guardrail audit"| API
    API --> Gate1
    Gate1 -->|"Intercepted"| Portal
    Gate1 -->|"Cleared"| Gate2
    Gate2 <--> Redis
    Gate2 -->|"Cache Miss"| Intent
    Intent -->|"Technical"| Fetch
    Fetch <--> Qdrant
    Fetch --> Synth --> Portkey
    Intent -->|"Memory Only"| Synth
    Graph <--> Checkpointer
    DocAI --> Qdrant
    DocAI --> GCSArchive
    EvalUI -->|"Archive JSON scorecards"| GCSArchive
```

---

## Repository Structure

| Component | Path | Responsibility |
| --- | --- | --- |
| **Orchestrator API** | [`src/platform_core/api_server.py`](src/platform_core/api_server.py) | FastAPI application wiring Guardrails Gate 1, Redis Gate 2, and LangGraph Gate 3 behind `/v1/ask` |
| **LLM Gateway** | [`src/platform_core/gateway/portkey_router.py`](src/platform_core/gateway/portkey_router.py) | Portkey failover strategy, `ChatOpenAI` proxy builder, and `x-portkey-cache-status` extraction |
| **Policy Guardrails** | [`src/platform_core/policy_rails/`](src/platform_core/policy_rails/rail_enforcer.py) | Colang intent specs & `PolicyRailEnforcer` intercepting adversarial/out-of-domain turns |
| **Agent Graph** | [`src/platform_core/agent_runtime/`](src/platform_core/agent_runtime/workflow_builder.py) | `IntentRouterStep` → `KnowledgeFetcherStep` (Qdrant + ONNX FlashRank) → `SynthesisActorStep` |
| **Memory & Cache** | [`src/platform_core/cloud_storage/`](src/platform_core/cloud_storage/semantic_cache.py) | Cloud SQL `CloudSqlCheckpointPool` and VPC Redis `MemorystoreSemanticCache` |
| **Eventarc Worker** | [`src/platform_core/ingestion_worker/worker_app.py`](src/platform_core/ingestion_worker/worker_app.py) | Dual-mode GCS Eventarc listener + CLI batch processor using Document AI & Office/HTML loaders |
| **EvalOps Service** | [`src/evalops_suite/`](src/evalops_suite/ragas_scorer.py) | Live probe collector, RAGAS 5-metric scorer, Jaccard tool accuracy, guardrail precision/recall, GCS history |
| **Chat Console** | [`src/chat_console/chat_portal.py`](src/chat_console/chat_portal.py) | Multi-turn Streamlit UI displaying trace breadcrumbs and cited evidence chunks |
| **Terraform IaC** | [`infra_terraform/`](infra_terraform/cloudrun_mesh.tf) | Complete GCP provisioning (VPC, Memorystore Redis, Cloud SQL Postgres 15, GCS, Eventarc, 4× Cloud Run) |
| **Containers & CI** | [`build/`](build/pipelines/cloudbuild-mesh.yaml) | Four dedicated microservice Dockerfiles and multi-target Cloud Build specs |

---

## EvalOps Verification Dimensions

The standalone EvalOps microservice ([`dashboard_app.py`](src/evalops_suite/dashboard_app.py)) quantifies production quality across both safety and retrieval accuracy:

1. **Guardrail Confusion Matrix (`GuardrailAccuracyAuditor`)**: Evaluates benign technical prompts alongside prompt-injection and off-topic edge cases against `/v1/ask`, calculating `precision`, `recall`, `accuracy`, and quadrant breakdowns (`TP/TN/FP/FN`).
2. **RAGAS Groundedness & Retrieval Scoring (`RagasEvaluationEngine`)**: Executes `Faithfulness`, `AnswerRelevancy`, `ContextPrecision`, `ContextRecall`, and `AnswerCorrectness` with chunked pacing and exponential `429` retry protection using Vertex AI embeddings (`text-embedding-004`).
3. **Agent Routing Determinism (`score_tool_routing_jaccard`)**: Computes zero-token Jaccard similarity comparing `observed_tools` (`policy_rail`, `vector_retriever`, `memory_responder`) against expected routing targets.
4. **Immutable Regression History (`GcsEvalHistoryStore`)**: Writes timestamped scorecard JSON artifacts directly into `gs://<archive-bucket>/evalops-reports/` for longitudinal comparison across gateway/prompt releases.

---

## Quickstart

```bash
# 1. Configure environment variables for local or cloud execution
cp .env.sample .env

# 2. Build all four microservice images via Cloud Build
gcloud builds submit . --config=build/pipelines/cloudbuild-mesh.yaml

# 3. Provision GCP VPC, Redis, Cloud SQL, GCS Eventarc, and Cloud Run services
cd infra_terraform
terraform init
terraform apply -var="gcp_project=YOUR_GCP_PROJECT"

# 4. Run local ingestion CLI / orchestrator API / EvalOps dashboard (dev mode)
uvicorn platform_core.api_server:orchestrator_api --host 0.0.0.0 --port 8000
streamlit run src/evalops_suite/dashboard_app.py
```

Detailed architectural breakdowns are documented across [`guides/`](guides/00-platform-blueprint.md).
