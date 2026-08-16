from __future__ import annotations
from app.core.config import get_settings
from .base import LLMProvider
from .grok import GrokLLM
from .mock import MockLLM


def make_llm() -> LLMProvider:
    s = get_settings()
    choice = s.llm_provider.lower()
    if choice == "mock":
        return MockLLM()
    if choice == "grok":
        return GrokLLM()
    # auto: use grok only if a key exists, else fall back to mock so the app always runs
    return GrokLLM() if s.xai_api_key else MockLLM()
