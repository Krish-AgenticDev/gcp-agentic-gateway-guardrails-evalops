"""NeMo Guardrails evaluation gate executing intent checks ahead of retrieval and synthesis."""

import logfire
from langchain_groq import ChatGroq
from nemoguardrails import LLMRails, RailsConfig

from platform_core.policy_rails.policy_definitions import (
    INTERCEPT_MARKERS,
    POLICY_COLANG_FLOWS,
    POLICY_YAML_SPEC,
)
from platform_core.settings_loader import PlatformConfig


class PolicyRailEnforcer:
    """Singleton wrapper owning initialized `LLMRails` state and synchronous screening calls."""

    def __init__(self, cfg: PlatformConfig) -> None:
        self._cfg = cfg
        self._rails_engine: LLMRails | None = None

    def initialize(self) -> None:
        """Instantiate `LLMRails` backed by the low-latency `llama-3.1-8b-instant` classifier."""
        classification_llm = ChatGroq(
            api_key=self._cfg.groq_primary_token,
            model=self._cfg.fast_guard_model,
            temperature=0,
        )
        compiled_cfg = RailsConfig.from_content(
            colang_content=POLICY_COLANG_FLOWS,
            yaml_content=POLICY_YAML_SPEC,
        )
        self._rails_engine = LLMRails(compiled_cfg, llm=classification_llm)
        logfire.info("PolicyRailEnforcer active", model=self._cfg.fast_guard_model)

    def inspect_query(self, user_text: str) -> tuple[bool, str | None]:
        """Screen incoming input; return `(True, canned_reply)` when intercepted else `(False, None)`."""
        if self._rails_engine is None:
            logfire.warning("PolicyRailEnforcer not initialized; bypassing screening gate.")
            return False, None

        with logfire.span("Policy Rail Screening"):
            rail_outcome = self._rails_engine.generate(
                messages=[{"role": "user", "content": user_text}]
            )
            rendered = (
                rail_outcome.get("content", "")
                if isinstance(rail_outcome, dict)
                else str(rail_outcome)
            )
            matched = any(tag in rendered for tag in INTERCEPT_MARKERS)
            if matched:
                logfire.info("Policy rail intercepted request", preview=user_text[:80])
                clean_reply = rendered
                for tag in INTERCEPT_MARKERS:
                    clean_reply = clean_reply.replace(tag, "").strip()
                return True, clean_reply

            logfire.info("Policy rail cleared request")
            return False, None
