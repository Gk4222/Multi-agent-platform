from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass
class LLMResult:
    text: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    mocked: bool = False


@runtime_checkable
class LLMProvider(Protocol):
    name: str
    async def complete(self, system: str, user: str, *, temperature: float = 0.0) -> LLMResult: ...
    async def healthcheck(self) -> dict: ...
