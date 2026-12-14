# 02 — LLM Gateway Failover & Caching

[`GatewayRoutingFactory`](../src/platform_core/gateway/portkey_router.py) centralizes provider resilience at the Portkey proxy layer:

- **Active-Passive Failover**: Primary inference targets `@primary-tier/llama-3.3-70b-versatile`; upon retry exhaustion (`429`/`503`), traffic automatically cascades to `@failover-tier/llama-3.1-8b-instant`.
- **LangChain Interoperability**: `IntentRouterStep` uses OpenAI-compatible `ChatOpenAI(base_url=PORTKEY_GATEWAY_URL)` with `createHeaders(...)` telemetry metadata (`capability_stage`, `_user`, `deployment_env`).
- **Response Cache Inspection**: `SynthesisActorStep` invokes `complete_prompt()` via the native SDK so HTTP header `x-portkey-cache-status` (`HIT`/`MISS`) surfaces directly inside trace logs.
