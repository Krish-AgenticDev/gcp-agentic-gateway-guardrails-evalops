"""Intent classification step deciding between memory-only conversation and technical vector retrieval."""

from typing import Any

import logfire

from platform_core.agent_runtime.graph_state import ConversationGraphState
from platform_core.gateway.portkey_router import GatewayRoutingFactory


class IntentRouterStep:
    """Routes incoming queries through the Portkey-backed LangChain proxy."""

    DIRECT_CONVERSATION_TOKEN = "MEMORY_ONLY"

    def __init__(self, gateway: GatewayRoutingFactory) -> None:
        self._routing_llm = gateway.build_langchain_proxy(workflow_stage="intent-router")

    @staticmethod
    def format_dialogue_history(turns: list[dict[str, str]]) -> str:
        """Render prior dialogue turns for context-aware routing."""
        lines: list[str] = []
        for turn in turns[:-1]:
            speaker = "User" if turn.get("role") == "user" else "Assistant"
            lines.append(f"{speaker}: {turn.get('content', '')}")
        return "\n".join(lines)

    def __call__(self, graph_state: ConversationGraphState) -> dict[str, Any]:
        """Classify user intent and emit updated search query + trace metadata."""
        turns = graph_state.get("dialogue_turns", [])
        latest_utterance = turns[-1]["content"] if turns else ""
        prior_transcript = self.format_dialogue_history(turns)

        directive = (
            "Evaluate the transcript and latest user utterance.\n"
            f"TRANSCRIPT:\n{prior_transcript}\n\n"
            f'LATEST UTTERANCE:\n"{latest_utterance}"\n\n'
            f"Rules:\n"
            f"- Output strictly '{self.DIRECT_CONVERSATION_TOKEN}' if the message can be resolved solely "
            "from conversational memory or greetings.\n"
            "- Otherwise output a crisp, refined technical search query covering Kubernetes, "
            "compute hardware, or enterprise networking.\n"
            "Return only the token or refined search phrase."
        )

        with logfire.span("Intent Router Step"):
            route_verdict = str(self._routing_llm.invoke(directive).content).strip()

        if route_verdict == self.DIRECT_CONVERSATION_TOKEN:
            return {
                "active_search_term": self.DIRECT_CONVERSATION_TOKEN,
                "stage_status": "Resolved via conversational checkpoint memory.",
                "execution_trace": ["Route: Conversational Memory", "Vector Lookup: Skipped"],
            }

        return {
            "active_search_term": route_verdict,
            "stage_status": f"Executing vector retrieval for: {route_verdict}",
            "execution_trace": ["Route: Technical RAG", f"Refined Query: {route_verdict}"],
        }
