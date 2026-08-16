"""Flagship: hard filter -> feature scoring -> weighted rank -> (optional) LLM re-rank."""
from __future__ import annotations
from app.domain.models import StudentProfile, MatchResult
from app.domain import scoring
from app.repositories.company_repository import CompanyRepository
from app.providers.embeddings.base import EmbeddingProvider


class RecommendationService:
    def __init__(self, repo: CompanyRepository, embedder: EmbeddingProvider) -> None:
        self.repo = repo
        self.embedder = embedder

    async def recommend(self, profile: StudentProfile, top_k: int = 10) -> list[MatchResult]:
        # Stage 1: hard eligibility filter (SQL)
        candidates = await self.repo.eligible_for(cpi=profile.cpi, departments=profile.departments)
        if not candidates:
            return []

        # Semantic signal: embed student card + company cards once
        student_text = " ".join(profile.skills) + " " + profile.raw_summary
        company_texts = [
            " ".join(c.required_skills + c.preferred_skills + [c.role or ""]) for c in candidates
        ]
        vectors = self.embedder.embed([student_text, *company_texts])
        student_vec, company_vecs = vectors[0], vectors[1:]

        salary_ceiling = max((c.ctc or 0) for c in candidates) or 1.0
        max_year = max((c.placement_year or 0) for c in candidates) or None

        # Stage 2+3: feature scoring + weighted rank
        results: list[MatchResult] = []
        for company, cvec in zip(candidates, company_vecs):
            sim = scoring.cosine(student_vec, cvec)
            results.append(scoring.score_company(profile, company, sim, salary_ceiling, max_year))

        results.sort(key=lambda r: r.score, reverse=True)
        return results[:top_k]

    def roadmap(self, results: list[MatchResult]) -> list[dict]:
        missing: list[str] = []
        for r in results:
            for s in r.missing_skills:
                if s not in missing:
                    missing.append(s)
        return scoring.build_roadmap(missing)
