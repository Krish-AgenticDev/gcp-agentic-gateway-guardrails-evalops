# 01 — Programmable Policy Guardrails

[`PolicyRailEnforcer`](../src/platform_core/policy_rails/rail_enforcer.py) enforces topic boundaries and security directives prior to expensive retrieval or synthesis:

- Uses fast classification inference (`llama-3.1-8b-instant`, `temperature=0`) backed by declarative Colang flows (`POLICY_COLANG_FLOWS`).
- Intercepts off-topic queries, prompt injection attempts (`block_prompt_injection`), and conversational dialog intents (`greeting`, `capabilities`, `farewell`) using explicit `INTERCEPT_MARKERS`.
- Stripped rail responses return immediately at Gate 1 (`Retrieval: Skipped`), avoiding Qdrant lookups and flagship token billing.
