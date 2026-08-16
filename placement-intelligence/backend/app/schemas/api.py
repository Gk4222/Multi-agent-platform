from __future__ import annotations
from typing import Any
from pydantic import BaseModel, Field


class Envelope(BaseModel):
    data: Any = None
    meta: dict = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)


class ChatRequest(BaseModel):
    message: str
    conversation_id: str | None = None


class CompareRequest(BaseModel):
    company_ids: list[int]


class RecommendRequest(BaseModel):
    resume_id: str
    top_k: int = 10
