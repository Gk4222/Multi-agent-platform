"""Deterministic-first intent router (Tier 1). Cheap, instant, no LLM."""
from __future__ import annotations
import re

_CTC = re.compile(r"(\d+(?:\.\d+)?)\s*(?:lpa|lakh|lakhs|l)\b", re.I)
_YEAR = re.compile(r"\b(20\d{2})\b")


def classify(message: str) -> tuple[str, dict]:
    m = message.lower()
    entities: dict = {}

    ctc = _CTC.search(m)
    if ctc:
        entities["ctc_min"] = float(ctc.group(1))
    year = _YEAR.search(m)
    if year:
        entities["year"] = int(year.group(1))

    if any(w in m for w in ["compare", " vs ", "versus"]):
        return "company.compare", entities
    if any(w in m for w in ["recommend", "suitable for me", "best fit"]):
        return "recommendation", entities
    if any(w in m for w in ["explain", "interview process", "selection process", "why", "trend"]):
        return "company.reasoning", entities
    # default: structured retrieval
    return "company.search", entities
