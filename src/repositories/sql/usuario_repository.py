"""Repositório SQL para a entidade universidade.usuario."""

from __future__ import annotations

from src.domain.models_sql import Usuario, UsuarioCreate, UsuarioUpdate
from src.repositories.sql.base import BaseSQLRepository


class UsuarioRepository(BaseSQLRepository[Usuario, UsuarioCreate, UsuarioUpdate, str | int]):
    """Operações CRUD parametrizadas para universidade.usuario."""

    model_class = Usuario
    table_name = "usuario"
    columns = (
        "cpf",
        "nome",
        "data_nascimento",
        "email",
        "telefone",
        "login",
        "senha",
    )
    pk_columns = ("cpf",)
    array_columns = ("email", "telefone")
    numeric_int_columns = ("cpf",)
