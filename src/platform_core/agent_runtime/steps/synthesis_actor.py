"""Final synthesis step invoking the native Portkey gateway and surfacing cache-hit telemetry."""

from typing import Any

import logfire

from platform_core.agent_runtime.graph_state import ConversationGraphState
from platform_core.agent_runtime.steps.intent_router import IntentRouterStep
from platform_core.gateway.portkey_router import GatewayRoutingFactory


class SynthesisActorStep:
    """Generates grounded answers via Portkey while capturing `x-portkey-cache-status` headers."""

    MAX_CONTEXT_BUDGET_CHARS = 25_000

    def __init__(self, gateway: GatewayRoutingFactory) -> None:
        self._gateway = gateway

    def _assemble_grounded_context(self, contexts: list[str]) -> str:
        assembled = ""
        for item in contexts:
            if len(assembled) + len(item) >= self.MAX_CONTEXT_BUDGET_CHARS:
                logfire.warning("Truncating retrieved evidence at gateway TPM safety budget.")
                break
            assembled += f"{item}\n\n"
        return assembled

    def __call__(self, graph_state: ConversationGraphState) -> dict[str, Any]:
        """Synthesize reply from memory or retrieved passages and update dialogue history."""
        turns = graph_state.get("dialogue_turns", [])
        latest_user_msg = turns[-1]["content"] if turns else ""
        prior_transcript = IntentRouterStep.format_dialogue_history(turns)
        search_term = graph_state.get("active_search_term", "")

        if search_term == IntentRouterStep.DIRECT_CONVERSATION_TOKEN:
            prompt_body = (
                "Respond concisely using the prior conversation transcript below.\n\n"
                f"TRANSCRIPT:\n{prior_transcript}\n\n"
                f'LATEST UTTERANCE:\n"{latest_user_msg}"'
            )
        else:
            evidence_block = self._assemble_grounded_context(
                graph_state.get("retrieved_contexts", [])
            )
            prompt_body = (
                "Act as a Principal Infrastructure Architect. Ground your answer strictly in the "
                "VERIFIED EVIDENCE below.\n\n"
                f"VERIFIED EVIDENCE:\n{evidence_block}\n"
                f"TRANSCRIPT:\n{prior_transcript}\n\n"
                f'QUESTION:\n"{latest_user_msg}"'
            )

        with logfire.span("Gateway Synthesis Step"):
            raw_reply = self._gateway.complete_prompt(prompt_body, temperature=0.1)
            answer_text = str(raw_reply.choices[0].message.content)
            gateway_cache_flag = self._gateway.read_cache_status_header(raw_reply)

            trace_entries = list(graph_state.get("execution_trace", []))
            if gateway_cache_flag == "HIT":
                trace_entries.append("Gateway Cache: HIT")
                status_text = "Served from Portkey gateway cache."
            else:
                status_text = "Generated grounded answer via LLM gateway."

            return {
                "synthesized_reply": answer_text,
                "stage_status": status_text,
                "execution_trace": trace_entries,
                "dialogue_turns": [{"role": "assistant", "content": answer_text}],
            }
