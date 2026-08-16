"""
All company SQL lives here (repository pattern). Queries are built from the schema
map so they adapt to your real column names. Identifiers are validated against the
map to avoid injection; user values are always passed as bound parameters.
"""
from __future__ import annotations
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.schema_map import COMPANY as C
from app.domain.models import CompanyRecord


def _split(val) -> list[str]:
    if val is None:
        return []
    if isinstance(val, (list, tuple)):
        return [str(x) for x in val]
    return [p.strip() for p in str(val).replace(";", ",").split(",") if p.strip()]


def _row_to_company(row) -> CompanyRecord:
    m = row._mapping
    def g(col):
        return m.get(col)
    return CompanyRecord(
        id=g(C.id),
        company_name=g(C.company_name),
        role=g(C.role),
        placement_year=g(C.placement_year),
        required_skills=_split(g(C.required_skills)),
        preferred_skills=_split(g(C.preferred_skills)),
        departments=_split(g(C.departments)),
        programs=_split(g(C.programs)),
        cpi_cutoff=g(C.cpi_cutoff),
        ctc=g(C.ctc),
        gross_salary=g(C.gross_salary),
        location=g(C.location),
        selection_process=g(C.selection_process),
        job_description=g(C.job_description),
    )


class CompanyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _select(self) -> str:
        cols = ", ".join(dict.fromkeys(C.all_columns()))  # dedupe, preserve order
        return f"SELECT {cols} FROM {C.table}"

    async def list_companies(self, limit: int = 50, offset: int = 0) -> list[CompanyRecord]:
        q = text(f"{self._select()} ORDER BY {C.company_name} LIMIT :limit OFFSET :offset")
        rows = (await self.session.execute(q, {"limit": limit, "offset": offset})).all()
        return [_row_to_company(r) for r in rows]

    async def get(self, company_id: int) -> CompanyRecord | None:
        q = text(f"{self._select()} WHERE {C.id} = :id")
        row = (await self.session.execute(q, {"id": company_id})).first()
        return _row_to_company(row) if row else None

    async def search(
        self, *, keyword: str | None = None, department: str | None = None,
        ctc_min: float | None = None, year: int | None = None, limit: int = 50,
    ) -> list[CompanyRecord]:
        clauses, params = [], {"limit": limit}
        if keyword:
            clauses.append(
                f"(LOWER({C.required_skills}) LIKE :kw OR LOWER({C.job_description}) LIKE :kw "
                f"OR LOWER({C.company_name}) LIKE :kw)"
            )
            params["kw"] = f"%{keyword.lower()}%"
        if department:
            clauses.append(f"LOWER({C.departments}) LIKE :dept")
            params["dept"] = f"%{department.lower()}%"
        if ctc_min is not None:
            clauses.append(f"{C.ctc} >= :ctc_min"); params["ctc_min"] = ctc_min
        if year is not None:
            clauses.append(f"{C.placement_year} = :year"); params["year"] = year
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        q = text(f"{self._select()}{where} ORDER BY {C.ctc} DESC NULLS LAST LIMIT :limit")
        rows = (await self.session.execute(q, params)).all()
        return [_row_to_company(r) for r in rows]

    async def eligible_for(
        self, *, cpi: float | None, departments: list[str], limit: int = 300,
    ) -> list[CompanyRecord]:
        """Hard eligibility pre-filter (Stage 1 of ranking)."""
        clauses, params = [], {"limit": limit}
        if cpi is not None:
            clauses.append(f"({C.cpi_cutoff} IS NULL OR {C.cpi_cutoff} <= :cpi)")
            params["cpi"] = cpi
        if departments:
            like = " OR ".join(f"LOWER({C.departments}) LIKE :d{i}" for i in range(len(departments)))
            clauses.append(f"({C.departments} IS NULL OR {like})")
            for i, d in enumerate(departments):
                params[f"d{i}"] = f"%{d.lower()}%"
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        q = text(f"{self._select()}{where} LIMIT :limit")
        rows = (await self.session.execute(q, params)).all()
        return [_row_to_company(r) for r in rows]

    async def analytics(self, dimension: str) -> list[dict]:
        col = {"year": C.placement_year, "dept": C.departments}.get(dimension, C.placement_year)
        q = text(
            f"SELECT {col} AS bucket, COUNT(*) AS n, AVG({C.ctc}) AS avg_ctc "
            f"FROM {C.table} GROUP BY {col} ORDER BY {col}"
        )
        rows = (await self.session.execute(q)).all()
        return [
            {"bucket": r._mapping["bucket"], "count": r._mapping["n"],
             "avg_ctc": float(r._mapping["avg_ctc"]) if r._mapping["avg_ctc"] else None}
            for r in rows
        ]
