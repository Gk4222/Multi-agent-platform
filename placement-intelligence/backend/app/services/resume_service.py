"""
Resume pipeline: extract -> structure -> normalize -> embed.
PDF/LLM parsing degrade gracefully so the endpoint always returns a valid profile.
"""
from __future__ import annotations
import importlib.util, io, re, uuid
from app.domain.models import StudentProfile
from app.domain import taxonomy
from app.providers.embeddings.base import EmbeddingProvider

# in-memory profile store (swap for a repository writing resume_profiles table)
_STORE: dict[str, StudentProfile] = {}

_SKILL_HINTS = list({*sum([[k, *v] for k, v in taxonomy._ALIASES.items()], [])})


def _extract_text(data: bytes, filename: str) -> str:
    if filename.lower().endswith(".pdf") and importlib.util.find_spec("pdfplumber"):
        try:
            import pdfplumber
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                return "\n".join(p.extract_text() or "" for p in pdf.pages)
        except Exception:  # noqa: BLE001
            pass
    try:
        return data.decode("utf-8", errors="ignore")
    except Exception:  # noqa: BLE001
        return ""


def _naive_parse(text: str) -> dict:
    low = text.lower()
    skills = [h for h in _SKILL_HINTS if re.search(rf"\b{re.escape(h)}\b", low)]
    cpi = None
    m = re.search(r"(?:cpi|cgpa|gpa)\D{0,5}(\d(?:\.\d+)?)", low)
    if m:
        try:
            cpi = float(m.group(1))
        except ValueError:
            pass
    return {"skills": taxonomy.normalize_many(skills), "cpi": cpi}


class ResumeService:
    def __init__(self, embedder: EmbeddingProvider) -> None:
        self.embedder = embedder

    async def process(self, data: bytes, filename: str) -> StudentProfile:
        text = _extract_text(data, filename)
        parsed = _naive_parse(text)
        profile = StudentProfile(
            resume_id=uuid.uuid4().hex,
            skills=parsed["skills"],
            cpi=parsed["cpi"],
            raw_summary=text[:500],
        )
        _STORE[profile.resume_id] = profile
        return profile

    def get(self, resume_id: str) -> StudentProfile | None:
        return _STORE.get(resume_id)
