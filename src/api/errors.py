"""Tradução padronizada de exceções de domínio e integridade para respostas HTTP amigáveis."""

from __future__ import annotations

from fastapi import HTTPException, status

from src.services.nosql_service import (
    NoSQLDomainError,
    NoSQLIntegrityError,
    NoSQLNotFoundError,
    NoSQLServiceError,
)
from src.services.sql_service import (
    EntityNotFoundError,
    SQLIntegrityError,
    SQLServiceError,
)


def raise_structured_http_error(exc: Exception) -> None:
    """Converte exceções das camadas de serviço em HTTPException com payload amigável."""
    if isinstance(exc, NoSQLIntegrityError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error_type": "integrity_error",
                "title": "Violação de Integridade no MongoDB",
                "message": str(exc),
                "field": exc.field,
                "constraint": exc.constraint or "Integridade Referencial / Chave Única",
                "suggestion": exc.suggestion
                or "Verifique se as chaves referenciadas existem ou se não há duplicidade.",
            },
        ) from exc

    if isinstance(exc, NoSQLDomainError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error_type": "domain_error",
                "title": "Violação de Domínio / Schema NoSQL",
                "message": str(exc),
                "field": exc.field,
                "constraint": exc.constraint or "Domínio / $jsonSchema",
                "suggestion": exc.suggestion
                or "Ajuste o valor do campo para um dos valores válidos do domínio.",
            },
        ) from exc

    if isinstance(exc, NoSQLNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_type": "not_found",
                "title": "Documento não encontrado",
                "message": str(exc),
                "field": exc.field,
                "constraint": "Existência de Registro",
                "suggestion": "Atualize a tabela para confirmar os identificadores existentes.",
            },
        ) from exc

    if isinstance(exc, NoSQLServiceError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_type": "service_error",
                "title": "Erro na Operação NoSQL",
                "message": str(exc),
                "field": exc.field,
                "constraint": exc.constraint,
                "suggestion": exc.suggestion,
            },
        ) from exc

    if isinstance(exc, SQLIntegrityError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error_type": "integrity_error",
                "title": "Violação de Integridade Relacional",
                "message": str(exc),
                "field": None,
                "constraint": "PK / FK / Unique / Check PostgreSQL",
                "suggestion": "Confira se o registro referenciado existe e se não há chave duplicada.",
            },
        ) from exc

    if isinstance(exc, EntityNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_type": "not_found",
                "title": "Referência ou Registro Inexistente",
                "message": str(exc),
                "field": None,
                "constraint": "Chave Estrangeira / Existência SQL",
                "suggestion": "Cadastre a entidade referenciada ou utilize um identificador válido.",
            },
        ) from exc

    if isinstance(exc, SQLServiceError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_type": "service_error",
                "title": "Erro na Operação Relacional",
                "message": str(exc),
                "field": None,
                "constraint": "SQLService",
                "suggestion": None,
            },
        ) from exc

    raise exc
