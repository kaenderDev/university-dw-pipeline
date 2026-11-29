"""Repositórios e validadores MongoDB para a Parte 2."""

from src.repositories.nosql.mongo_schema_validators import (
    ensure_collections_and_indexes,
    get_constraints_summary,
)
from src.repositories.nosql.repositories import (
    BaseNoSQLRepository,
    CursoNoSQLRepository,
    EstudanteNoSQLRepository,
    RepositoryDuplicateError,
    RepositorySchemaError,
    UsuarioNoSQLRepository,
    VinculoNoSQLRepository,
)

__all__ = [
    "BaseNoSQLRepository",
    "CursoNoSQLRepository",
    "EstudanteNoSQLRepository",
    "RepositoryDuplicateError",
    "RepositorySchemaError",
    "UsuarioNoSQLRepository",
    "VinculoNoSQLRepository",
    "ensure_collections_and_indexes",
    "get_constraints_summary",
]
