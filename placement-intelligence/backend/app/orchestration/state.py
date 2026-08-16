from __future__ import annotations
from typing import Any, TypedDict


class GraphState(TypedDict, total=False):
    raw_input: str
    intent: str
    entities: dict[str, Any]
    retrieval_results: list[dict]
    llm_used: bool
    response: str
    db_error: str
