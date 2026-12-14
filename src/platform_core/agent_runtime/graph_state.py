"""Typed graph state schema tracking dialogue turns, retrieved passages, and execution breadcrumbs."""

import operator
from typing import Annotated, TypedDict


class ConversationGraphState(TypedDict):
    """Shared state dictionary passed between LangGraph execution nodes."""

    dialogue_turns: Annotated[list[dict[str, str]], operator.add]
    active_search_term: str
    retrieved_contexts: list[str]
    execution_trace: list[str]
    stage_status: str
    synthesized_reply: str
