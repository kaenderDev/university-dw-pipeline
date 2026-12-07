"""Exceções compartilhadas pela camada de serviço NoSQL (Parte 2)."""

from __future__ import annotations


class NoSQLServiceError(Exception):
    """Exceção base da camada de serviço NoSQL."""

    def __init__(
        self,
        message: str,
        *,
        field: str | None = None,
        constraint: str | None = None,
        suggestion: str | None = None,
    ) -> None:
        super().__init__(message)
        self.field = field
        self.constraint = constraint
        self.suggestion = suggestion


class NoSQLNotFoundError(NoSQLServiceError):
    """Lançada quando o documento solicitado ou referenciado não existe."""


class NoSQLIntegrityError(NoSQLServiceError):
    """Lançada em violações de chave única, FK cruzada ou ON DELETE RESTRICT."""


class NoSQLDomainError(NoSQLServiceError):
    """Lançada em violações de domínio, not null ou $jsonSchema."""
