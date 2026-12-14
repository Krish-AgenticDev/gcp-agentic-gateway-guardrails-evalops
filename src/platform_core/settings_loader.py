"""Centralized environment settings loader for Cloud Run microservices and offline tooling."""

from dataclasses import dataclass
import os

from dotenv import load_dotenv


@dataclass(frozen=True)
class PlatformConfig:
    """Typed runtime configuration resolved from process environment variables."""

    gcp_project: str
    gcp_region: str
    docai_region: str
    docai_processor_id: str | None
    landing_bucket: str
    archive_bucket: str

    qdrant_endpoint: str | None
    qdrant_token: str | None
    qdrant_collection: str

    groq_primary_token: str | None
    groq_backup_token: str | None
    groq_judge_token: str | None
    flagship_model: str
    fast_guard_model: str

    gateway_api_token: str | None
    gateway_profile_id: str | None
    primary_route_slug: str
    secondary_route_slug: str

    pg_host: str | None
    pg_username: str | None
    pg_password: str | None
    pg_database: str
    ephemeral_memory_mode: bool

    cache_redis_host: str
    cache_redis_port: int
    enable_semantic_cache: bool
    semantic_similarity_cutoff: float
    cache_ttl_sec: int


def load_platform_config() -> PlatformConfig:
    """Load `.env` variables, propagate tracing settings, and construct `PlatformConfig`."""
    load_dotenv()

    os.environ["LANGCHAIN_TRACING_V2"] = os.getenv("LANGSMITH_TRACE_ENABLED", "true")
    os.environ["LANGCHAIN_API_KEY"] = os.getenv("LANGSMITH_KEY", "")
    os.environ["LANGCHAIN_PROJECT"] = os.getenv("LANGSMITH_WORKSPACE", "agentic-evalops")
    os.environ["LANGCHAIN_ENDPOINT"] = os.getenv(
        "LANGSMITH_ENDPOINT", "https://api.smith.langchain.com"
    )

    return PlatformConfig(
        gcp_project=os.getenv("AGENTIC_GCP_PROJECT", "unset-gcp-project"),
        gcp_region=os.getenv("AGENTIC_GCP_REGION", "us-central1"),
        docai_region=os.getenv("DOCAI_PROCESSOR_REGION", "us"),
        docai_processor_id=os.getenv("DOCAI_PROCESSOR_ID"),
        landing_bucket=os.getenv("GCS_LANDING_BUCKET", "agentic-landing-docs"),
        archive_bucket=os.getenv("GCS_ARCHIVE_BUCKET", "agentic-processed-docs"),
        qdrant_endpoint=os.getenv("QDRANT_ENDPOINT_URL"),
        qdrant_token=os.getenv("QDRANT_ACCESS_TOKEN"),
        qdrant_collection=os.getenv("QDRANT_INDEX_COLLECTION", "platform_knowledge_v2"),
        groq_primary_token=os.getenv("GROQ_PRIMARY_TOKEN"),
        groq_backup_token=os.getenv("GROQ_BACKUP_TOKEN"),
        groq_judge_token=os.getenv("GROQ_JUDGE_TOKEN"),
        flagship_model="llama-3.3-70b-versatile",
        fast_guard_model="llama-3.1-8b-instant",
        gateway_api_token=os.getenv("GATEWAY_API_TOKEN"),
        gateway_profile_id=os.getenv("GATEWAY_PROFILE_ID"),
        primary_route_slug="primary-tier",
        secondary_route_slug="failover-tier",
        pg_host=os.getenv("PG_HOST"),
        pg_username=os.getenv("PG_USERNAME"),
        pg_password=os.getenv("PG_PASSWORD"),
        pg_database=os.getenv("PG_DATABASE", "agent_checkpoints"),
        ephemeral_memory_mode=os.getenv("EPHEMERAL_MEMORY_MODE", "true").lower() == "true",
        cache_redis_host=os.getenv("CACHE_REDIS_HOST", "localhost"),
        cache_redis_port=int(os.getenv("CACHE_REDIS_PORT", "6379")),
        enable_semantic_cache=os.getenv("ENABLE_SEMANTIC_CACHE", "false").lower() == "true",
        semantic_similarity_cutoff=float(os.getenv("SEMANTIC_SIMILARITY_CUTOFF", "0.15")),
        cache_ttl_sec=int(os.getenv("CACHE_TTL_SEC", "3600")),
    )
