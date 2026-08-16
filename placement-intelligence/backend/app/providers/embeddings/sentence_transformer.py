"""Real embeddings via sentence-transformers/all-MiniLM-L6-v2 (loaded lazily)."""
from __future__ import annotations


class SentenceTransformerEmbedding:
    name = "sentence-transformer"

    def __init__(self, model_name: str, dim: int) -> None:
        self.dim = dim
        self._model_name = model_name
        self._model = None

    def _lazy(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer  # imported lazily
            self._model = SentenceTransformer(self._model_name)
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        model = self._lazy()
        return [v.tolist() for v in model.encode(texts, normalize_embeddings=True)]

    def healthcheck(self) -> dict:
        return {"available": True, "detail": f"{self._model_name}"}
