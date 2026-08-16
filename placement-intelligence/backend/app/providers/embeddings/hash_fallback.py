"""Deterministic hash-based embeddings. Zero deps, so the app runs even without the model.
Not semantically meaningful -- clearly a fallback -- but keeps every code path alive."""
from __future__ import annotations
import hashlib, math


class HashEmbedding:
    name = "hash-fallback"

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for t in texts:
            vec = [0.0] * self.dim
            for token in t.lower().split():
                h = int(hashlib.md5(token.encode()).hexdigest(), 16)
                vec[h % self.dim] += 1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out

    def healthcheck(self) -> dict:
        return {"available": True, "detail": "hash fallback (install sentence-transformers for real embeddings)"}
