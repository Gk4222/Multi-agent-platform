from __future__ import annotations
from app.orchestration.graph import run_graph
from app.providers.llm.base import LLMProvider
from app.services.company_service import CompanyService


class ChatService:
    def __init__(self, llm: LLMProvider, company_service: CompanyService) -> None:
        self.llm = llm
        self.company_service = company_service

    async def handle(self, message: str) -> dict:
        return await run_graph(message, self.llm, self.company_service)
