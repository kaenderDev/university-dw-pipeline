"""Repositório SQL para a entidade universidade.turma."""

from __future__ import annotations

from src.domain.models_sql import Turma, TurmaCreate, TurmaUpdate
from src.repositories.sql.base import BaseSQLRepository


class TurmaRepository(BaseSQLRepository[Turma, TurmaCreate, TurmaUpdate, int]):
    """Operações CRUD parametrizadas para universidade.turma."""

    model_class = Turma
    table_name = "turma"
    columns = (
        "id_turma",
        "cod_disc",
        "numero",
        "ano",
        "semestre",
    )
    pk_columns = ("id_turma",)
    exclude_none_on_create = ("id_turma",)
