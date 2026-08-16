from __future__ import annotations
from dataclasses import asdict
from fastapi import APIRouter, Depends, File, UploadFile
from app.schemas.api import Envelope, ChatRequest, CompareRequest, RecommendRequest
from app.core.exceptions import NotFoundError
from app.api import deps

router = APIRouter()


@router.post("/chat")
async def chat(req: ChatRequest, svc=Depends(deps.get_chat_service)):
    return Envelope(data=await svc.handle(req.message))


@router.get("/companies")
async def list_companies(limit: int = 50, offset: int = 0, svc=Depends(deps.get_company_service)):
    rows = await svc.list(limit, offset)
    return Envelope(data=[asdict(r) for r in rows], meta={"count": len(rows)})


@router.get("/companies/{company_id}")
async def get_company(company_id: int, svc=Depends(deps.get_company_service)):
    row = await svc.get(company_id)
    if not row:
        raise NotFoundError(f"company {company_id} not found")
    return Envelope(data=asdict(row))


@router.get("/search")
async def search(q: str | None = None, department: str | None = None,
                 ctc_min: float | None = None, year: int | None = None,
                 svc=Depends(deps.get_company_service)):
    rows = await svc.search(keyword=q, department=department, ctc_min=ctc_min, year=year)
    return Envelope(data=[asdict(r) for r in rows], meta={"count": len(rows)})


@router.post("/compare")
async def compare(req: CompareRequest, svc=Depends(deps.get_company_service)):
    rows = await svc.compare(req.company_ids)
    return Envelope(data=[asdict(r) for r in rows])


@router.get("/analytics")
async def analytics(dimension: str = "year", svc=Depends(deps.get_company_service)):
    return Envelope(data=await svc.analytics(dimension))


@router.post("/resume/upload")
async def upload_resume(file: UploadFile = File(...), svc=Depends(deps.get_resume_service)):
    data = await file.read()
    profile = await svc.process(data, file.filename or "resume.pdf")
    return Envelope(data=asdict(profile))


@router.post("/recommend")
async def recommend(req: RecommendRequest,
                    rec=Depends(deps.get_recommendation_service),
                    resume=Depends(deps.get_resume_service)):
    profile = resume.get(req.resume_id)
    if not profile:
        raise NotFoundError(f"resume {req.resume_id} not found (upload first)")
    results = await rec.recommend(profile, req.top_k)
    payload = [
        {"company": asdict(r.company), "score": r.score, "features": r.features.as_dict(),
         "strengths": r.strengths, "weaknesses": r.weaknesses, "missing_skills": r.missing_skills}
        for r in results
    ]
    return Envelope(data={"recommendations": payload, "roadmap": rec.roadmap(results)})
