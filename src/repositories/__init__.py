"""Camada de repositórios do sistema (SQL e NoSQL)."""

from src.repositories.sql import (
    BaseSQLRepository,
    LecionaRepository,
    ProfessorRepository,
    TurmaRepository,
    UsuarioRepository,
)

__all__ = [
    "BaseSQLRepository",
    "LecionaRepository",
    "ProfessorRepository",
    "TurmaRepository",
    "UsuarioRepository",
]
