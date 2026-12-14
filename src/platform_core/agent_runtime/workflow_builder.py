"""Compiles the cyclic LangGraph workflow with PostgresSaver or MemorySaver fallback persistence."""

from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
import logfire

from platform_core.agent_runtime.graph_state import ConversationGraphState
from platform_core.agent_runtime.steps.intent_router import IntentRouterStep
from platform_core.agent_runtime.steps.knowledge_fetcher import KnowledgeFetcherStep
from platform_core.agent_runtime.steps.synthesis_actor import SynthesisActorStep
from platform_core.cloud_storage.postgres_pool import CloudSqlCheckpointPool
from platform_core.gateway.portkey_router import GatewayRoutingFactory
from platform_core.retrieval.cross_reranker import OnnxCrossReranker
from platform_core.retrieval.qdrant_store import QdrantKnowledgeRepository
from platform_core.retrieval.vertex_embedder import VertexTextEmbedder
from platform_core.settings_loader import PlatformConfig


def select_execution_branch(graph_state: ConversationGraphState) -> str:
    """Conditional edge router directing technical queries through vector retrieval."""
    if graph_state.get("active_search_term") == IntentRouterStep.DIRECT_CONVERSATION_TOKEN:
        return "synthesize"
    return "fetch_knowledge"


def _initialize_checkpointer(cfg: PlatformConfig) -> Any:
    if cfg.ephemeral_memory_mode:
        logfire.info("Using ephemeral MemorySaver checkpointer.")
        return MemorySaver()

    try:
        from langgraph.checkpoint.postgres import PostgresSaver

        pg_pool = CloudSqlCheckpointPool(cfg).acquire_pool()
        if pg_pool is None:
            return MemorySaver()

        pg_saver = PostgresSaver(pg_pool)
        pg_saver.setup()
        logfire.info("PostgreSQL PostgresSaver checkpointer initialized.")
        return pg_saver
    except Exception as exc:
        logfire.warning(f"Falling back to MemorySaver after Postgres init error: {exc}")
        return MemorySaver()


def build_compiled_workflow(cfg: PlatformConfig, embedder: VertexTextEmbedder) -> Any:
    """Construct, wire, and compile the stateful LangGraph RAG execution runtime."""
    gateway = GatewayRoutingFactory(cfg)
    vector_repo = QdrantKnowledgeRepository(cfg, embedder)
    reranker = OnnxCrossReranker()

    intent_step = IntentRouterStep(gateway)
    fetcher_step = KnowledgeFetcherStep(vector_repo, reranker)
    synthesis_step = SynthesisActorStep(gateway)

    graph = StateGraph(ConversationGraphState)
    graph.add_node("route_intent", intent_step)
    graph.add_node("fetch_knowledge", fetcher_step)
    graph.add_node("synthesize", synthesis_step)

    graph.set_entry_point("route_intent")
    graph.add_conditional_edges(
        "route_intent",
        select_execution_branch,
        {"fetch_knowledge": "fetch_knowledge", "synthesize": "synthesize"},
    )
    graph.add_edge("fetch_knowledge", "synthesize")
    graph.add_edge("synthesize", END)

    return graph.compile(checkpointer=_initialize_checkpointer(cfg))
