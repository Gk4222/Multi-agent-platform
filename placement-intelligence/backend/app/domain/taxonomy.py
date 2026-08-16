"""
Skill normalization. The single most important correctness layer for matching:
"JS", "Javascript" and "Node" must collapse to canonical skills, and related
skills (Docker -> containerization) give partial credit.

Seeded with a small starter map; in production this is grown from the distinct
skills in your dataset + logged unmapped skills.
"""
from __future__ import annotations
import re

# canonical -> aliases
_ALIASES: dict[str, list[str]] = {
    "python": ["py", "python3"],
    "javascript": ["js", "ecmascript", "node", "nodejs", "node.js"],
    "typescript": ["ts"],
    "docker": ["dockerized", "containers", "containerization"],
    "kubernetes": ["k8s"],
    "postgresql": ["postgres", "psql", "postgre"],
    "machine learning": ["ml", "machinelearning"],
    "deep learning": ["dl"],
    "sql": ["structured query language"],
    "react": ["reactjs", "react.js"],
    "aws": ["amazon web services"],
    "c++": ["cpp", "cplusplus"],
}

# lightweight "implies" edges for partial credit and roadmap ordering
_EDGES: dict[str, set[str]] = {
    "kubernetes": {"docker"},
    "docker": {"containerization"},
    "deep learning": {"machine learning"},
    "react": {"javascript"},
    "typescript": {"javascript"},
}

_ALIAS_INDEX: dict[str, str] = {}
for canon, aliases in _ALIASES.items():
    _ALIAS_INDEX[canon] = canon
    for a in aliases:
        _ALIAS_INDEX[a] = canon


def _clean(token: str) -> str:
    return re.sub(r"\s+", " ", token.strip().lower())


def normalize(skill: str) -> str:
    c = _clean(skill)
    return _ALIAS_INDEX.get(c, c)


def normalize_many(skills: list[str]) -> list[str]:
    seen, out = set(), []
    for s in skills:
        n = normalize(s)
        if n and n not in seen:
            seen.add(n)
            out.append(n)
    return out


def related(skill: str) -> set[str]:
    return _EDGES.get(normalize(skill), set())
