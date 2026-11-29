"""Repositório SQL para a entidade associativa universidade.leciona."""

from __future__ import annotations

from sqlalchemy.orm import Session

from src.domain.models_sql import Leciona, LecionaCreate, LecionaUpdate
from src.repositories.sql.base import BaseSQLRepository


def _resolve_leciona_pk(
    id_turma: int | tuple[int, str],
    mat_professor: str | None = None,
) -> tuple[int, str]:
    """Normaliza chave primária composta passada como tupla ou argumentos separados."""
    if isinstance(id_turma, tuple):
        if mat_professor is not None:
            raise ValueError(
                "Informe a chave composta como tupla (id_turma, mat_professor) "
                "ou como dois argumentos, não ambos."
            )
        if len(id_turma) != 2:
            raise ValueError("Chave composta de leciona deve conter (id_turma, mat_professor).")
        return id_turma
    if mat_professor is None:
        raise ValueError("mat_professor é obrigatório quando id_turma não é uma tupla.")
    return (id_turma, mat_professor)


class LecionaRepository(
    BaseSQLRepository[Leciona, LecionaCreate, LecionaUpdate, tuple[int, str]]
):
    """Operações CRUD parametrizadas para universidade.leciona."""

    model_class = Leciona
    table_name = "leciona"
    columns = (
        "id_turma",
        "mat_professor",
    )
    pk_columns = ("id_turma", "mat_professor")

    def get_by_id(
        self,
        id_turma: int | tuple[int, str],
        mat_professor: str | None = None,
        *,
        session: Session | None = None,
    ) -> Leciona | None:
        """Busca vínculo Leciona aceitando (id_turma, mat_professor) ou args separados."""
        pk = _resolve_leciona_pk(id_turma, mat_professor)
        return super().get_by_id(pk, session=session)

    def update(
        self,
        id_turma: int | tuple[int, str],
        mat_professor_or_data: str | LecionaUpdate,
        data: LecionaUpdate | None = None,
        *,
        session: Session | None = None,
    ) -> Leciona | None:
        """Atualiza vínculo Leciona aceitando tupla ou argumentos separados para a PK."""
        if isinstance(mat_professor_or_data, LecionaUpdate):
            if data is not None:
                raise ValueError("Argumento data duplicado ao atualizar leciona.")
            pk = _resolve_leciona_pk(id_turma)
            update_payload = mat_professor_or_data
        else:
            if data is None:
                raise ValueError("Objeto LecionaUpdate é obrigatório para atualização.")
            pk = _resolve_leciona_pk(id_turma, mat_professor_or_data)
            update_payload = data
        return super().update(pk, update_payload, session=session)

    def delete(
        self,
        id_turma: int | tuple[int, str],
        mat_professor: str | None = None,
        *,
        session: Session | None = None,
    ) -> Leciona | None:
        """Remove vínculo Leciona e retorna o registro removido via RETURNING."""
        pk = _resolve_leciona_pk(id_turma, mat_professor)
        return super().delete(pk, session=session)
