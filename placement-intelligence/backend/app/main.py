from __future__ import annotations
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.core.config import get_settings
from app.core.logging import configure_logging, new_request_id
from app.core.exceptions import DomainError
from sqlalchemy.exc import SQLAlchemyError
from app.api.routes import router
from app.api import deps
from app.db.session import db_healthcheck

settings = get_settings()
configure_logging(settings.log_level)
log = logging.getLogger("app")

app = FastAPI(title="AI Placement Intelligence Platform", version="1.0.0")
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_list,
    allow_methods=["*"], allow_headers=["*"], allow_credentials=True,
)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    rid = new_request_id()
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    return response


@app.exception_handler(DomainError)
async def domain_error_handler(_: Request, exc: DomainError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"data": None, "meta": {}, "errors": [exc.message], "code": exc.code},
    )


@app.exception_handler(OSError)
@app.exception_handler(SQLAlchemyError)
async def dependency_error_handler(_: Request, exc: Exception):
    """DB/connection problems become a clean 503, never a leaked 500 stack trace."""
    log.warning("dependency error: %s", exc)
    return JSONResponse(
        status_code=503,
        content={"data": None, "meta": {}, "code": "dependency_unavailable",
                 "errors": ["Database unavailable. Check DATABASE_URL and that Postgres is running."]},
    )


@app.get("/health")
async def health():
    """Never fails -- reports the status of each optional component."""
    return {
        "status": "ok",
        "env": settings.app_env,
        "components": {
            "database": await db_healthcheck(),
            "llm": await deps.get_llm().healthcheck(),
            "embeddings": deps.get_embedder().healthcheck(),
            "cache": await deps.get_cache().healthcheck(),
        },
    }


app.include_router(router)
