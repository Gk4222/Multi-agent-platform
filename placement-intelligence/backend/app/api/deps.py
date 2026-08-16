"""Dependency wiring (DI). Providers are singletons; per-request DB session."""
from __future__ import annotations
from functools import lru_cache
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_session
from app.repositories.company_repository import CompanyRepository
from app.services.company_service import CompanyService
from app.services.chat_service import ChatService
from app.services.resume_service import ResumeService
from app.services.recommendation_service import RecommendationService
from app.providers.llm.factory import make_llm
from app.providers.embeddings.factory import make_embedding
from app.providers.cache.factory import make_cache


@lru_cache
def get_llm():
    return make_llm()


@lru_cache
def get_embedder():
    return make_embedding()


@lru_cache
def get_cache():
    return make_cache()


@lru_cache
def get_resume_service() -> ResumeService:
    return ResumeService(get_embedder())


def get_company_service(session: AsyncSession = Depends(get_session)) -> CompanyService:
    return CompanyService(CompanyRepository(session))


def get_chat_service(session: AsyncSession = Depends(get_session)) -> ChatService:
    return ChatService(get_llm(), CompanyService(CompanyRepository(session)))


def get_recommendation_service(session: AsyncSession = Depends(get_session)) -> RecommendationService:
    return RecommendationService(CompanyRepository(session), get_embedder())
