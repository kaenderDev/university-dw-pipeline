"""Aplicação FastAPI principal para o painel web de Engenharia de Dados."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from src.api.dependencies import AppRuntime
from src.api.routers import dw_analytics, nosql_crud, sql_crud

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"


def get_runtime(request: Request) -> AppRuntime:
    """Obtém o AppRuntime associado à instância FastAPI."""
    return request.app.state.runtime


def create_app(runtime: AppRuntime | None = None) -> FastAPI:
    """Cria e configura a aplicação FastAPI com lifespan e endpoints de status."""

    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI):
        if getattr(fastapi_app.state, "runtime", None) is None:
            fastapi_app.state.runtime = AppRuntime()
        try:
            yield
        finally:
            if getattr(fastapi_app.state, "owns_runtime", True):
                fastapi_app.state.runtime.close()

    fastapi_app = FastAPI(
        title="Sistema Integrado de Engenharia de Dados",
        description="API para CRUD Relacional (Parte 1), CRUD NoSQL (Parte 2) e Analytics DW (Parte 3).",
        version="1.0.0",
        lifespan=lifespan,
    )
    fastapi_app.state.runtime = runtime
    fastapi_app.state.owns_runtime = runtime is None

    fastapi_app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @fastapi_app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        first = errors[0] if errors else {}
        loc = [str(part) for part in first.get("loc", ()) if part != "body"]
        field_name = ".".join(loc) if loc else None
        msg = first.get("msg", "Valor inválido para o domínio do campo.")
        is_nosql = request.url.path.startswith("/api/nosql")
        return JSONResponse(
            status_code=422,
            content={
                "detail": {
                    "error_type": "domain_error",
                    "title": (
                        "Violação de Domínio / Not Null no MongoDB"
                        if is_nosql
                        else "Erro de Validação de Domínio / Not Null"
                    ),
                    "message": msg,
                    "field": field_name,
                    "constraint": "Pydantic / Domínio & Not Null",
                    "suggestion": "Confira os valores permitidos, formatos (ex.: CPF numérico) e campos obrigatórios.",
                }
            },
        )

    fastapi_app.include_router(sql_crud.router)
    fastapi_app.include_router(nosql_crud.router)
    fastapi_app.include_router(dw_analytics.router)

    @fastapi_app.get("/api/health", tags=["Infraestrutura"])
    def get_health(request: Request) -> dict[str, Any]:
        """Retorna status em tempo real das 3 conexões de banco de dados."""
        return get_runtime(request).health_snapshot()

    @fastapi_app.post("/api/health/reconnect", tags=["Infraestrutura"])
    def reconnect_databases(request: Request) -> dict[str, Any]:
        """Força reconexão com PostgreSQL Operacional, MongoDB e PostgreSQL DW."""
        return get_runtime(request).reconnect_all()

    if FRONTEND_DIST.exists():
        fastapi_app.mount(
            "/",
            StaticFiles(directory=str(FRONTEND_DIST), html=True),
            name="frontend-static",
        )

    return fastapi_app


app = create_app()
