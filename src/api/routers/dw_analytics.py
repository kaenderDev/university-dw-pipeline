"""Endpoints REST para a Parte 3 — Analytics Data Warehouse (Esquema Estrela)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request

from src.services.dw_analytics_service import DWAnalyticsService

router = APIRouter(prefix="/api/dw", tags=["Parte 3 · Analytics DW"])


def _service(request: Request) -> DWAnalyticsService:
    return request.app.state.runtime.dw_service


@router.get("/filters")
def get_dw_filters(request: Request) -> dict[str, Any]:
    """Retorna opções de filtro das dimensões do Data Warehouse."""
    return _service(request).get_filter_options()


@router.get("/overview")
def get_dw_overview(
    request: Request,
    departamento: str | None = Query(default=None),
    disciplina: str | None = Query(default=None),
    ano_inicio: int = Query(default=2020, ge=2000, le=2100),
    ano_fim: int = Query(default=2026, ge=2000, le=2100),
    fonte_origem: str | None = Query(default=None),
) -> dict[str, Any]:
    """Retorna KPIs e séries agregadas de aprovação/reprovação e notas do PostgreSQL DW."""
    return _service(request).get_overview(
        departamento=departamento or None,
        disciplina=disciplina or None,
        ano_inicio=ano_inicio,
        ano_fim=ano_fim,
        fonte_origem=fonte_origem or None,
    )


@router.get("/turmas")
def get_dw_turmas(
    request: Request,
    departamento: str | None = Query(default=None),
    disciplina: str | None = Query(default=None),
    ano_inicio: int = Query(default=2020, ge=2000, le=2100),
    ano_fim: int = Query(default=2026, ge=2000, le=2100),
    fonte_origem: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> list[dict[str, Any]]:
    """Lista turmas detalhadas da fato_turma unidas às dimensões."""
    return _service(request).list_fact_rows(
        departamento=departamento or None,
        disciplina=disciplina or None,
        ano_inicio=ano_inicio,
        ano_fim=ano_fim,
        fonte_origem=fonte_origem or None,
        limit=limit,
    )
