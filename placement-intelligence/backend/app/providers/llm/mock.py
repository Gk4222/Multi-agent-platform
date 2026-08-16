"""Deterministic offline LLM. Keeps the whole app runnable with no API key."""
from __future__ import annotations
from .base import LLMResult


class MockLLM:
    name = "mock"

    async def complete(self, system: str, user: str, *, temperature: float = 0.0) -> LLMResult:
        summary = user.strip().splitlines()[0][:220] if user.strip() else ""
        text = (
            "[mock-llm] No LLM key configured, returning a grounded stub. "
            f"Query understood as: \"{summary}\". "
            "Configure XAI_API_KEY in .env to enable real reasoning."
        )
        return LLMResult(text=text, model="mock", mocked=True)

    async def healthcheck(self) -> dict:
        return {"available": True, "detail": "mock provider active"}
