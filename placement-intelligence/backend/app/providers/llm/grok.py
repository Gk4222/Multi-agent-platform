"""Grok provider via xAI's OpenAI-compatible endpoint. Key read from env, never hardcoded."""
from __future__ import annotations
import httpx
from .base import LLMResult
from app.core.config import get_settings


class GrokLLM:
    name = "grok"

    def __init__(self) -> None:
        s = get_settings()
        self._key = s.xai_api_key
        self._model = s.llm_model
        self._base = s.llm_base_url.rstrip("/")
        self._timeout = s.llm_timeout_s

    async def complete(self, system: str, user: str, *, temperature: float = 0.0) -> LLMResult:
        payload = {
            "model": self._model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        headers = {"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.post(f"{self._base}/chat/completions", json=payload, headers=headers)
            r.raise_for_status()
            data = r.json()
        choice = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        return LLMResult(
            text=choice, model=self._model,
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
        )

    async def healthcheck(self) -> dict:
        if not self._key:
            return {"available": False, "detail": "XAI_API_KEY missing"}
        return {"available": True, "detail": f"grok configured ({self._model})"}
