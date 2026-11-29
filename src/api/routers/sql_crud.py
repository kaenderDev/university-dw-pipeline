"""Endpoints REST para a Parte 1 — CRUD Relacional (PostgreSQL / SQLService)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import text

from src.api.errors import raise_structured_http_error
from src.domain.models_sql import (
    Leciona,
    LecionaCreate,
    LecionaUpdate,
    Professor,
    ProfessorCreate,
    ProfessorUpdate,
    TipoFormacao,
    TipoJornada,
    Turma,
    TurmaCreate,
    TurmaUpdate,
    Usuario,
    UsuarioCreate,
    UsuarioUpdate,
)
from src.services.sql_service import SQLService, SQLServiceError

router = APIRouter(prefix="/api/sql", tags=["Parte 1 · CRUD Relacional"])


class ProfessorCompostoCreate(BaseModel):
    usuario: UsuarioCreate
    professor: ProfessorCreate


class TurmaCompostaCreate(BaseModel):
    turma: TurmaCreate
    mat_professor: str


def _service(request: Request) -> SQLService:
    return request.app.state.runtime.sql_service


@router.get("/referencias")
def get_referencias(request: Request) -> dict[str, Any]:
    """Lista departamentos, disciplinas, semestres e domínios para auxiliar os formulários."""
    pg = request.app.state.runtime.pg_operacional
    with pg.get_session() as session:
        is_sqlite = session.get_bind().dialect.name == "sqlite"
        prefix = "" if is_sqlite else "universidade."

        deptos = [
            dict(row)
            for row in session.execute(
                text(f"SELECT cod_depto, nome FROM {prefix}departamento ORDER BY cod_depto")
            ).mappings()
        ]
        disciplinas = [
            dict(row)
            for row in session.execute(
                text(f"SELECT cod_disc, nome FROM {prefix}disciplina ORDER BY cod_disc")
            ).mappings()
        ]
        semestres = [
            dict(row)
            for row in session.execute(
                text(
                    f"SELECT ano, semestre FROM {prefix}semestre "
                    "ORDER BY ano DESC, semestre DESC"
                )
            ).mappings()
        ]

    return {
        "departamentos": deptos,
        "disciplinas": disciplinas,
        "semestres": semestres,
        "formacoes": [item.value for item in TipoFormacao],
        "jornadas": [item.value for item in TipoJornada],
    }


# -----------------------------------------------------------------------------
# Usuários
# -----------------------------------------------------------------------------


@router.get("/usuarios", response_model=list[Usuario])
def list_usuarios(request: Request) -> list[Usuario]:
    return _service(request).list_usuarios()


@router.post("/usuarios", response_model=Usuario, status_code=201)
def create_usuario(payload: UsuarioCreate, request: Request) -> Usuario:
    try:
        return _service(request).create_usuario(payload)
    except SQLServiceError as exc:
        raise_structured_http_error(exc)


@router.put("/usuarios/{cpf}", response_model=Usuario)
def update_usuario(cpf: str, payload: UsuarioUpdate, request: Request) -> Usuario:
    try:
        return _service(request).update_usuario(cpf, payload)
    except SQLServiceError as exc:
        raise_structured_http_error(exc)


@router.delete("/usuarios/{cpf}", response_model=Usuario)
def delete_usuario(cpf: str, request: Request) -> Usuario:
    try:
        return _service(request).delete_usuario(cpf)
    except SQLServiceError as exc:
        raise_structured_http_error(exc)


# -----------------------------------------------------------------------------
# Professores
# -----------------------------------------------------------------------------


@router.get("/professores", response_model=list[Professor])
def list_professores(request: Request) -> list[Professor]:
    return _service(request).list_professores()


@router.post("/professores", response_model=Professor, status_code=201)
def create_professor(payload: ProfessorCreate, request: Request) -> Professor:
    try:
        return _service(request).create_professor(payload)
    except SQLServiceError as exc:
        raise_structured_http_error(exc)


@router.post("/professores/composto", status_code=201)
def create_professor_composto(
    payload: ProfessorCompostoCreate, request: Request
) -> dict[str, Any]:
    try:
        usuario, professor = _service(request).criar_professor_com_usuario(
            payload.usuario, payload.professor
        )
        return {"usuario": usuario.model_dump(), "professor": professor.model_dump()}
    except SQLServiceError as exc:
        raise_structured_http_error(exc)


@router.put("/professores/{mat_professor}", response_model=Professor)
def update_professor(
    mat_professor: str, payload: ProfessorUpdate, request: Request
) -> Professor:
    try:
        return _service(request).update_professor(mat_professor, payload)
    except SQLServiceError as exc:
        raise_structured_http_error(exc)


@router.delete("/professores/{mat_professor}", response_model=Professor)
def delete_professor(mat_professor: str, request: Request) -> Professor:
    try:
        return _service(request).delete_professor(mat_professor)
    except SQLServiceError as exc:
        raise_structured_http_error(exc)


# -----------------------------------------------------------------------------
# Turmas
# -----------------------------------------------------------------------------


@router.get("/turmas", response_model=list[Turma])
def list_turmas(request: Request) -> list[Turma]:
    return _service(request).list_turmas()


@router.post("/turmas", response_model=Turma, status_code=201)
def create_turma(payload: TurmaCreate, request: Request) -> Turma:
    try:
        return _service(request).create_turma(payload)
    except SQLServiceError as exc:
        raise_structured_http_error(exc)


@router.post("/turmas/composto", status_code=201)
def create_turma_composta(
    payload: TurmaCompostaCreate, request: Request
) -> dict[str, Any]:
    try:
        turma, leciona = _service(request).criar_turma_com_professor(
            payload.turma, payload.mat_professor
        )
        return {"turma": turma.model_dump(), "leciona": leciona.model_dump()}
    except SQLServiceError as exc:
        raise_structured_http_error(exc)


@router.put("/turmas/{id_turma}", response_model=Turma)
def update_turma(id_turma: int, payload: TurmaUpdate, request: Request) -> Turma:
    try:
        return _service(request).update_turma(id_turma, payload)
    except SQLServiceError as exc:
        raise_structured_http_error(exc)


@router.delete("/turmas/{id_turma}", response_model=Turma)
def delete_turma(id_turma: int, request: Request) -> Turma:
    try:
        return _service(request).delete_turma(id_turma)
    except SQLServiceError as exc:
        raise_structured_http_error(exc)


# -----------------------------------------------------------------------------
# Leciona
# -----------------------------------------------------------------------------


@router.get("/leciona", response_model=list[Leciona])
def list_leciona(request: Request) -> list[Leciona]:
    return _service(request).list_leciona()


@router.post("/leciona", response_model=Leciona, status_code=201)
def create_leciona(payload: LecionaCreate, request: Request) -> Leciona:
    try:
        return _service(request).create_leciona(payload)
    except SQLServiceError as exc:
        raise_structured_http_error(exc)


@router.put("/leciona/{id_turma}/{mat_professor}", response_model=Leciona)
def update_leciona(
    id_turma: int,
    mat_professor: str,
    payload: LecionaUpdate,
    request: Request,
) -> Leciona:
    try:
        return _service(request).update_leciona(id_turma, mat_professor, payload)
    except SQLServiceError as exc:
        raise_structured_http_error(exc)


@router.delete("/leciona/{id_turma}/{mat_professor}", response_model=Leciona)
def delete_leciona(
    id_turma: int, mat_professor: str, request: Request
) -> Leciona:
    try:
        return _service(request).delete_leciona(id_turma, mat_professor)
    except SQLServiceError as exc:
        raise_structured_http_error(exc)
