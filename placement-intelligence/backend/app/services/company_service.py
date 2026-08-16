from __future__ import annotations
from app.repositories.company_repository import CompanyRepository
from app.domain.models import CompanyRecord


class CompanyService:
    def __init__(self, repo: CompanyRepository) -> None:
        self.repo = repo

    async def list(self, limit=50, offset=0) -> list[CompanyRecord]:
        return await self.repo.list_companies(limit, offset)

    async def get(self, company_id: int) -> CompanyRecord | None:
        return await self.repo.get(company_id)

    async def search(self, **kwargs) -> list[CompanyRecord]:
        return await self.repo.search(**kwargs)

    async def compare(self, company_ids: list[int]) -> list[CompanyRecord]:
        out = []
        for cid in company_ids:
            c = await self.repo.get(cid)
            if c:
                out.append(c)
        return out

    async def analytics(self, dimension: str) -> list[dict]:
        return await self.repo.analytics(dimension)
