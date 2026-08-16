"""
LangGraph supervisor: routes to deterministic company retrieval and only invokes
the LLM for reasoning/synthesis nodes. Falls back to a plain sequential run if
langgraph is unavailable, so the app always works.
"""
from __future__ import annotations
import importlib.util
from app.orchestration.state import GraphState
from app.orchestration.router import classify
from app.providers.llm.base import LLMProvider
from app.services.company_service import CompanyService

_SYSTEM = (
    "You are a placement-intelligence assistant. Answer ONLY from the provided "
    "structured records. Never invent companies, salaries, or numbers."
)


async def _retrieve(state: GraphState, company_service: CompanyService) -> GraphState:
    e = state.get("entities", {})
    try:
        companies = await company_service.search(
            keyword=state["raw_input"] if state["intent"] == "company.search" else None,
            ctc_min=e.get("ctc_min"), year=e.get("year"), limit=10,
        )
        state["retrieval_results"] = [
            {"company": c.company_name, "role": c.role, "ctc": c.ctc,
             "year": c.placement_year, "skills": c.required_skills}
            for c in companies
        ]
    except Exception as exc:  # noqa: BLE001 -- degrade gracefully if DB/mapping unavailable
        import logging
        logging.getLogger(__name__).warning("retrieval unavailable: %s", exc)
        state["retrieval_results"] = []
        state["db_error"] = str(exc)
    return state


async def _respond(state: GraphState, llm: LLMProvider) -> GraphState:
    results = state.get("retrieval_results", [])
    if state["intent"] in {"company.reasoning"} and results:
        facts = "\n".join(str(r) for r in results)
        out = await llm.complete(_SYSTEM, f"Question: {state['raw_input']}\nRecords:\n{facts}")
        state["response"], state["llm_used"] = out.text, True
    elif not results:
        if state.get("db_error"):
            state["response"] = ("Database not reachable yet. Configure DATABASE_URL and the "
                                 "schema map, then retry. (App is running in degraded mode.)")
        else:
            state["response"] = "No matching companies found in the dataset."
        state["llm_used"] = False
    else:
        top = ", ".join(f"{r['company']} ({r['ctc']} CTC)" for r in results[:5] if r["company"])
        state["response"], state["llm_used"] = f"Matches: {top}", False
    return state


async def run_graph(message: str, llm: LLMProvider, company_service: CompanyService) -> dict:
    intent, entities = classify(message)
    state: GraphState = {"raw_input": message, "intent": intent, "entities": entities}

    if importlib.util.find_spec("langgraph"):
        from langgraph.graph import StateGraph, END

        async def retrieve_node(s: GraphState) -> GraphState:
            return await _retrieve(s, company_service)

        async def respond_node(s: GraphState) -> GraphState:
            return await _respond(s, llm)

        builder = StateGraph(GraphState)
        builder.add_node("retrieve", retrieve_node)
        builder.add_node("respond", respond_node)
        builder.set_entry_point("retrieve")
        builder.add_edge("retrieve", "respond")
        builder.add_edge("respond", END)
        graph = builder.compile()
        final = await graph.ainvoke(state)
    else:
        final = await _respond(await _retrieve(state, company_service), llm)

    return {
        "intent": final["intent"],
        "response": final.get("response", ""),
        "llm_used": final.get("llm_used", False),
        "sources": final.get("retrieval_results", []),
    }
