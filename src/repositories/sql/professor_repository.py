"""Repositório SQL para a entidade universidade.professor."""

from __future__ import annotations

from src.domain.models_sql import Professor, ProfessorCreate, ProfessorUpdate
from src.repositories.sql.base import BaseSQLRepository


class ProfessorRepository(
    BaseSQLRepository[Professor, ProfessorCreate, ProfessorUpdate, str]
):
    """Operações CRUD parametrizadas para universidade.professor."""

    model_class = Professor
    table_name = "professor"
    columns = (
        "mat_professor",
        "cpf",
        "departamento",
        "formacao",
        "data_admissao",
        "tipo_jornada_trabalho",
        "salario",
    )
    pk_columns = ("mat_professor",)
    numeric_int_columns = ("cpf",)
