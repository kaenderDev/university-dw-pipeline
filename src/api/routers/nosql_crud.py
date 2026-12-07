"""Endpoints REST para a Parte 2 — CRUD NoSQL (MongoDB / NoSQLService)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request, status

from src.api.errors import raise_structured_http_error
from src.domain.models_nosql import (
    GRAU_VALUES,
    NIVEL_VALUES,
    STATUS_VINCULO_VALUES,
    TURNO_VALUES,
    CursoNoSQL,
    CursoNoSQLCreate,
    CursoNoSQLUpdate,
    EstudanteNoSQL,
    EstudanteNoSQLCreate,
    EstudanteNoSQLUpdate,
    UsuarioNoSQL,
    UsuarioNoSQLCreate,
    UsuarioNoSQLUpdate,
    VinculoNoSQL,
    VinculoNoSQLCreate,
    VinculoNoSQLUpdate,
)
from src.domain.models_nosql_catalog import CATALOG_KEY_FIELDS
from src.services.nosql_catalog_service import CatalogService
from src.services.nosql_service import NoSQLService, NoSQLServiceError
from src.services.script_loader import ScriptLoadError

router = APIRouter(prefix="/api/nosql", tags=["Parte 2 · CRUD NoSQL"])


def _service(request: Request) -> NoSQLService:
    return request.app.state.runtime.nosql_service


def _catalog(request: Request) -> CatalogService:
    service = _service(request)
    return CatalogService(service.connection, integrity=service.integrity, ensure_constraints=False)


CORE_COLLECTIONS = {
    "usuarios": "cpf",
    "estudantes": "matricula",
    "cursos": "codigo",
    "vinculos": "id_vinculo",
}


@router.get("/constraints")
def get_constraints(request: Request) -> dict[str, Any]:
    """Retorna as regras de domínio, índices únicos e validadores ativos no MongoDB."""
    summary = _service(request).constraints_info()
    summary["domains"] = {
        "status_vinculo": list(STATUS_VINCULO_VALUES),
        "grau": list(GRAU_VALUES),
        "turno": list(TURNO_VALUES),
        "nivel": list(NIVEL_VALUES),
    }
    return summary


@router.get("/colecoes")
def count_collections(request: Request) -> dict[str, int]:
    """Quantidade de documentos em cada uma das 16 coleções (mostra o efeito da carga e do CRUD)."""
    service = _service(request)
    catalog = _catalog(request)
    counts = {name: service.connection.get_collection(name).count_documents({}) for name in CORE_COLLECTIONS}
    counts.update({name: catalog.count(name) for name in CATALOG_KEY_FIELDS})
    return counts


@router.get("/colecoes/{name}")
def list_catalog_collection(
    name: str, request: Request, limit: int | None = None, offset: int = 0
) -> list[dict[str, Any]]:
    """Lista os documentos de uma das 12 coleções do catálogo (somente leitura)."""
    try:
        return _catalog(request).list_all(name, limit=limit, offset=offset)
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)


@router.post("/seed")
def seed_nosql_data(request: Request) -> dict[str, int]:
    """Carrega as linhas do script original universidade nas 16 coleções (idempotente)."""
    try:
        return _service(request).seed_sample_data()
    except ScriptLoadError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error_type": "integrity_error",
                "title": "Conflito com dados que já estão no MongoDB",
                "message": str(exc),
                "field": None,
                "constraint": "Índice único / chave de negócio",
                "suggestion": "Use \"Apagar dados do MongoDB\" e depois carregue o script de novo.",
            },
        ) from exc
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)


@router.post("/limpar")
def clear_nosql_data(request: Request) -> dict[str, int]:
    """Apaga todos os documentos das 16 coleções (validadores e índices continuam)."""
    return _service(request).clear_all_data()


# -----------------------------------------------------------------------------
# Usuários NoSQL
# -----------------------------------------------------------------------------


@router.get("/usuarios", response_model=list[UsuarioNoSQL])
def list_usuarios(request: Request) -> list[UsuarioNoSQL]:
    return _service(request).list_usuarios()


@router.post("/usuarios", response_model=UsuarioNoSQL, status_code=201)
def create_usuario(payload: UsuarioNoSQLCreate, request: Request) -> UsuarioNoSQL:
    try:
        return _service(request).create_usuario(payload)
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)


@router.put("/usuarios/{cpf}", response_model=UsuarioNoSQL)
def update_usuario(cpf: str, payload: UsuarioNoSQLUpdate, request: Request) -> UsuarioNoSQL:
    try:
        return _service(request).update_usuario(cpf, payload)
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)


@router.delete("/usuarios/{cpf}", response_model=UsuarioNoSQL)
def delete_usuario(cpf: str, request: Request) -> UsuarioNoSQL:
    try:
        return _service(request).delete_usuario(cpf)
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)


# -----------------------------------------------------------------------------
# Cursos NoSQL
# -----------------------------------------------------------------------------


@router.get("/cursos", response_model=list[CursoNoSQL])
def list_cursos(request: Request) -> list[CursoNoSQL]:
    return _service(request).list_cursos()


@router.post("/cursos", response_model=CursoNoSQL, status_code=201)
def create_curso(payload: CursoNoSQLCreate, request: Request) -> CursoNoSQL:
    try:
        return _service(request).create_curso(payload)
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)


@router.put("/cursos/{codigo}", response_model=CursoNoSQL)
def update_curso(codigo: str, payload: CursoNoSQLUpdate, request: Request) -> CursoNoSQL:
    try:
        return _service(request).update_curso(codigo, payload)
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)


@router.delete("/cursos/{codigo}", response_model=CursoNoSQL)
def delete_curso(codigo: str, request: Request) -> CursoNoSQL:
    try:
        return _service(request).delete_curso(codigo)
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)


# -----------------------------------------------------------------------------
# Estudantes NoSQL
# -----------------------------------------------------------------------------


@router.get("/estudantes", response_model=list[EstudanteNoSQL])
def list_estudantes(request: Request) -> list[EstudanteNoSQL]:
    return _service(request).list_estudantes()


@router.post("/estudantes", response_model=EstudanteNoSQL, status_code=201)
def create_estudante(payload: EstudanteNoSQLCreate, request: Request) -> EstudanteNoSQL:
    try:
        return _service(request).create_estudante(payload)
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)


@router.put("/estudantes/{matricula}", response_model=EstudanteNoSQL)
def update_estudante(
    matricula: str, payload: EstudanteNoSQLUpdate, request: Request
) -> EstudanteNoSQL:
    try:
        return _service(request).update_estudante(matricula, payload)
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)


@router.delete("/estudantes/{matricula}", response_model=EstudanteNoSQL)
def delete_estudante(matricula: str, request: Request) -> EstudanteNoSQL:
    try:
        return _service(request).delete_estudante(matricula)
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)


# -----------------------------------------------------------------------------
# Vínculos NoSQL
# -----------------------------------------------------------------------------


@router.get("/vinculos", response_model=list[VinculoNoSQL])
def list_vinculos(request: Request) -> list[VinculoNoSQL]:
    return _service(request).list_vinculos()


@router.post("/vinculos", response_model=VinculoNoSQL, status_code=201)
def create_vinculo(payload: VinculoNoSQLCreate, request: Request) -> VinculoNoSQL:
    try:
        return _service(request).create_vinculo(payload)
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)


@router.put("/vinculos/{id_vinculo}", response_model=VinculoNoSQL)
def update_vinculo(
    id_vinculo: str, payload: VinculoNoSQLUpdate, request: Request
) -> VinculoNoSQL:
    try:
        return _service(request).update_vinculo(id_vinculo, payload)
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)


@router.delete("/vinculos/{id_vinculo}", response_model=VinculoNoSQL)
def delete_vinculo(id_vinculo: str, request: Request) -> VinculoNoSQL:
    try:
        return _service(request).delete_vinculo(id_vinculo)
    except NoSQLServiceError as exc:
        raise_structured_http_error(exc)
