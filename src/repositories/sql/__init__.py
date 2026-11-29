"""Repositórios SQL (Repository Pattern) para a Parte 1."""

from src.repositories.sql.base import BaseSQLRepository
from src.repositories.sql.leciona_repository import LecionaRepository
from src.repositories.sql.professor_repository import ProfessorRepository
from src.repositories.sql.turma_repository import TurmaRepository
from src.repositories.sql.usuario_repository import UsuarioRepository

__all__ = [
    "BaseSQLRepository",
    "LecionaRepository",
    "ProfessorRepository",
    "TurmaRepository",
    "UsuarioRepository",
]
