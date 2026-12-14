"""FastAPI orchestrator microservice uniting Gate 1 Guardrails, Gate 2 Redis Cache, and Gate 3 LangGraph."""

import os

import logfire
from dotenv import load_dotenv

load_dotenv()
logfire.configure(token=os.getenv("LOGFIRE_WRITE_TOKEN"), service_name="agentic-orchestrator")

from fastapi import FastAPI, Response
from pydantic import BaseModel

from platform_core.agent_runtime.workflow_builder import build_compiled_workflow
from platform_core.cloud_storage.semantic_cache import MemorystoreSemanticCache
from platform_core.policy_rails.rail_enforcer import PolicyRailEnforcer
from platform_core.retrieval.vertex_embedder import VertexTextEmbedder
from platform_core.settings_loader import load_platform_config


class AskPayload(BaseModel):
    """Inbound query schema supporting thread-scoped checkpoint persistence."""

    question: str
    session_key: str = "default_session"


def create_orchestrator_api() -> FastAPI:
    """Instantiate FastAPI application with guardrails startup initialization and `/v1/ask` route."""
    cfg = load_platform_config()
    embedder = VertexTextEmbedder(cfg)
    semantic_cache = MemorystoreSemanticCache(cfg, embedder)
    rail_enforcer = PolicyRailEnforcer(cfg)
    agent_graph = build_compiled_workflow(cfg, embedder)

    service = FastAPI(title="GCP Agentic RAG Orchestrator API", version="2.0.0")

    @service.on_event("startup")
    def warm_policy_rails() -> None:
        rail_enforcer.initialize()

    @service.get("/healthz")
    def health_probe() -> dict[str, str]:
        return {"status": "healthy", "service": "agentic-orchestrator"}

    @service.get("/topology-diagram")
    def render_graph_png() -> Response | dict[str, str]:
        try:
            mermaid_png = agent_graph.get_graph().draw_mermaid_png()
            return Response(content=mermaid_png, media_type="image/png")
        except Exception as exc:
            return {"error": f"Topology rendering unavailable: {exc}"}

    @service.post("/v1/ask")
    def handle_ask(payload: AskPayload) -> dict[str, object]:
        query_text = payload.question
        run_cfg = {"configurable": {"thread_id": payload.session_key}}
        initial_graph_input = {
            "dialogue_turns": [{"role": "user", "content": query_text}],
            "active_search_term": "",
            "retrieved_contexts": [],
            "execution_trace": ["Initialized"],
            "stage_status": "Evaluating...",
        }

        try:
            # Gate 1: NeMo Programmable Guardrails
            intercepted, rail_reply = rail_enforcer.inspect_query(query_text)
            if intercepted:
                return {
                    "question": query_text,
                    "answer": rail_reply,
                    "trace": ["Gate 1: Policy Rail Triggered", "Vector Lookup: Skipped"],
                    "status": "Intercepted by policy rail.",
                    "contexts": [],
                }

            # Gate 2: Memorystore Semantic Cache
            cached_answer = semantic_cache.lookup_similar_answer(query_text)
            if cached_answer:
                return {
                    "question": query_text,
                    "answer": cached_answer,
                    "trace": ["Gate 2: Semantic Vector Cache HIT"],
                    "status": "Returned from Redis semantic cache.",
                    "contexts": [],
                }

            # Gate 3: Cyclic LangGraph Execution + Portkey Gateway
            outcome = agent_graph.invoke(initial_graph_input, config=run_cfg)
            generated_reply = str(outcome.get("synthesized_reply", ""))
            semantic_cache.record_answer(query_text, generated_reply)

            return {
                "question": query_text,
                "answer": generated_reply,
                "trace": outcome.get("execution_trace", []),
                "status": outcome.get("stage_status", "Completed."),
                "contexts": outcome.get("retrieved_contexts", []),
            }
        except Exception as exc:
            logfire.error(f"Orchestrator failure during /v1/ask: {exc}")
            return {
                "question": query_text,
                "answer": "An upstream processing error occurred. Please retry your request.",
                "trace": ["Execution aborted due to internal exception."],
                "status": "failed",
                "contexts": [],
            }

    return service


orchestrator_api = create_orchestrator_api()
