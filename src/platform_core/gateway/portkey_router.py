"""Portkey LLM Gateway factory supporting failover chains, bounded retries, caching, and LCEL proxies."""

from typing import Any

from langchain_openai import ChatOpenAI
from portkey_ai import PORTKEY_GATEWAY_URL, Portkey, createHeaders

from platform_core.settings_loader import PlatformConfig


class GatewayRoutingFactory:
    """Provides both native Portkey SDK dispatchers and OpenAI-compatible LangChain clients."""

    def __init__(self, cfg: PlatformConfig) -> None:
        self._cfg = cfg
        self._failover_policy = self.build_failover_policy()
        self._native_client = Portkey(
            api_key=cfg.gateway_api_token or "unconfigured",
            config=self._failover_policy,
        )

    def build_failover_policy(self) -> dict[str, Any]:
        """Construct active-passive routing with simple caching and bounded 429/503 retries."""
        return {
            "strategy": dict(mode="fallback"),
            "cache": dict(mode="simple"),
            "retry": {
                "attempts": 2,
                "on_status_codes": [429, 503],
            },
            "targets": [
                {
                    "override_params": {
                        "model": f"@{self._cfg.primary_route_slug}/{self._cfg.flagship_model}"
                    }
                },
                {
                    "override_params": {
                        "model": f"@{self._cfg.secondary_route_slug}/{self._cfg.fast_guard_model}"
                    }
                },
            ],
        }

    def build_langchain_proxy(self, workflow_stage: str = "rag-pipeline") -> ChatOpenAI:
        """Instantiate an OpenAI-compatible `ChatOpenAI` instance routed via Portkey headers."""
        proxy_headers = createHeaders(
            api_key=self._cfg.gateway_api_token or "unconfigured",
            config=self._failover_policy,
            metadata={
                "capability_stage": workflow_stage,
                "_user": "agentic-platform",
                "deployment_env": "production",
            },
        )
        openai_kwargs: dict[str, Any] = {
            "api_key": self._cfg.gateway_api_token or "unconfigured",
            "base_url": PORTKEY_GATEWAY_URL,
            "model": f"@{self._cfg.primary_route_slug}/{self._cfg.flagship_model}",
            "temperature": 0,
            "default_headers": proxy_headers,
        }
        return ChatOpenAI(**openai_kwargs)

    def complete_prompt(self, user_prompt: str, temperature: float = 0.1) -> Any:
        """Execute a completion via the native Portkey client so cache headers remain readable."""
        return self._native_client.chat.completions.create(
            messages=[{"role": "user", "content": user_prompt}],
            temperature=temperature,
        )

    @staticmethod
    def read_cache_status_header(raw_completion: Any) -> str:
        """Inspect underlying HTTP headers for `x-portkey-cache-status`; defaults to `'MISS'`."""
        for attr_name in ("_raw_response", "_response", "_http_response"):
            http_obj = getattr(raw_completion, attr_name, None)
            if http_obj is None:
                continue
            header_val = getattr(http_obj, "headers", {}).get("x-portkey-cache-status", "")
            if header_val:
                return str(header_val).upper()
        return "MISS"
