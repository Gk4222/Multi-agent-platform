from __future__ import annotations
import importlib.util
from app.core.config import get_settings
from .base import EmbeddingProvider
from .hash_fallback import HashEmbedding
from .sentence_transformer import SentenceTransformerEmbedding


def _has(pkg: str) -> bool:
    return importlib.util.find_spec(pkg) is not None


def make_embedding() -> EmbeddingProvider:
    s = get_settings()
    choice = s.embedding_provider.lower()
    if choice == "hash":
        return HashEmbedding(s.embedding_dim)
    if choice == "sentence_transformer":
        return SentenceTransformerEmbedding(s.embedding_model, s.embedding_dim)
    # auto
    if _has("sentence_transformers"):
        return SentenceTransformerEmbedding(s.embedding_model, s.embedding_dim)
    return HashEmbedding(s.embedding_dim)
