"""
Explainable recommendation ranking.

Design (see blueprint sec.10):
  Stage 1  hard eligibility filter (done in the service, via SQL)
  Stage 2  feature computation  (this module)
  Stage 3  weighted linear score -> every score decomposes into readable reasons
  Stage 4  optional LLM re-rank of top-K (service)

Weights live in config, not code, so they are tunable and later learnable (LTR).
"""
from __future__ import annotations
from app.domain.models import CompanyRecord, StudentProfile, FeatureBreakdown, MatchResult
from app.domain import taxonomy

# Tunable weights (would move to config / be learned once outcome data exists)
WEIGHTS = {
    "skill_overlap": 0.40,
    "semantic_fit": 0.25,
    "salary_fit": 0.15,
    "selectivity_fit": 0.10,
    "recency_trend": 0.10,
}


def _weighted_skill_overlap(student: list[str], required: list[str], preferred: list[str]) -> tuple[float, list[str]]:
    s = set(taxonomy.normalize_many(student))
    req = taxonomy.normalize_many(required)
    pref = taxonomy.normalize_many(preferred)
    if not req and not pref:
        return 0.0, []
    got, total, missing = 0.0, 0.0, []
    for skill in req:
        total += 1.0
        if skill in s:
            got += 1.0
        elif s & taxonomy.related(skill):
            got += 0.5          # partial credit via taxonomy edge
        else:
            missing.append(skill)
    for skill in pref:
        total += 0.5
        if skill in s:
            got += 0.5
        elif s & taxonomy.related(skill):
            got += 0.25
    score = got / total if total else 0.0
    return min(score, 1.0), missing


def _salary_fit(ctc: float | None, ceiling: float) -> float:
    if not ctc or ceiling <= 0:
        return 0.5
    return min(ctc / ceiling, 1.0)


def compute_features(
    student: StudentProfile,
    company: CompanyRecord,
    semantic_sim: float,
    salary_ceiling: float,
    max_year: int | None,
) -> tuple[FeatureBreakdown, list[str]]:
    overlap, missing = _weighted_skill_overlap(
        student.skills, company.required_skills, company.preferred_skills
    )
    year = company.placement_year or 0
    recency = 0.5
    if max_year and year:
        recency = max(0.0, 1.0 - (max_year - year) * 0.2)
    fb = FeatureBreakdown(
        skill_overlap=round(overlap, 4),
        semantic_fit=round(max(0.0, min(semantic_sim, 1.0)), 4),
        salary_fit=round(_salary_fit(company.ctc, salary_ceiling), 4),
        selectivity_fit=round(0.5, 4),  # neutral until competition data is modeled
        recency_trend=round(recency, 4),
    )
    return fb, missing


def score_company(
    student: StudentProfile,
    company: CompanyRecord,
    semantic_sim: float,
    salary_ceiling: float,
    max_year: int | None,
) -> MatchResult:
    fb, missing = compute_features(student, company, semantic_sim, salary_ceiling, max_year)
    contributions = {k: WEIGHTS[k] * getattr(fb, k) for k in WEIGHTS}
    total = round(sum(contributions.values()), 4)

    ranked = sorted(contributions.items(), key=lambda kv: kv[1], reverse=True)
    strengths = [f"{k.replace('_', ' ')} (+{v:.2f})" for k, v in ranked if v >= 0.08][:3]
    weaknesses = [f"low {k.replace('_', ' ')}" for k, v in ranked if v < 0.03][:3]
    if missing:
        weaknesses.append("missing: " + ", ".join(missing[:5]))

    return MatchResult(
        company=company, score=total, features=fb,
        strengths=strengths or ["balanced profile match"],
        weaknesses=weaknesses or ["no significant gaps"],
        missing_skills=missing,
    )


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    return max(0.0, min(dot, 1.0))  # inputs are already normalized


def build_roadmap(missing: list[str]) -> list[dict]:
    """Order missing skills so prerequisites come first (taxonomy edges)."""
    ordered, seen = [], set()
    for skill in missing:
        for pre in taxonomy.related(skill):
            if pre not in seen:
                seen.add(pre); ordered.append({"skill": pre, "reason": f"prerequisite for {skill}"})
        if skill not in seen:
            seen.add(skill); ordered.append({"skill": skill, "reason": "required by target companies"})
    return ordered
