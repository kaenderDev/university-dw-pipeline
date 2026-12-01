"""Repositório base genérico com queries parametrizadas e cláusula RETURNING."""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import date, datetime
from enum import Enum
from typing import Any, ClassVar, Generic, TypeVar

from pydantic import BaseModel
from sqlalchemy import RowMapping, text
from sqlalchemy.orm import Session

from src.domain.models_sql import normalize_cpf
from src.infrastructure.postgres_connection import PostgresConnection

ModelT = TypeVar("ModelT", bound=BaseModel)
CreateT = TypeVar("CreateT", bound=BaseModel)
UpdateT = TypeVar("UpdateT", bound=BaseModel)
IdT = TypeVar("IdT")


class BaseSQLRepository(Generic[ModelT, CreateT, UpdateT, IdT]):
    """Classe base para repositórios SQL usando Repository Pattern e RETURNING."""

    model_class: ClassVar[type[Any]]
    table_name: ClassVar[str]
    schema_name: ClassVar[str] = "universidade"
    columns: ClassVar[tuple[str, ...]]
    pk_columns: ClassVar[tuple[str, ...]]
    exclude_none_on_create: ClassVar[tuple[str, ...]] = ()
    array_columns: ClassVar[tuple[str, ...]] = ()
    numeric_int_columns: ClassVar[tuple[str, ...]] = ()

    def __init__(self, connection: PostgresConnection) -> None:
        self.connection = connection

    @contextmanager
    def _session_scope(self, session: Session | None = None) -> Iterator[Session]:
        """Reutiliza uma sessão existente ou abre uma transação gerenciada."""
        if session is not None:
            yield session
            return
        with self.connection.get_session() as owned_session:
            yield owned_session

    def _is_sqlite(self, session: Session) -> bool:
        """Identifica se a sessão ativa está usando fallback SQLite."""
        return session.get_bind().dialect.name == "sqlite"

    def _qualified_table(self, session: Session) -> str:
        """Retorna nome qualificado no PostgreSQL ou nome simples no SQLite."""
        if self._is_sqlite(session):
            return self.table_name
        return f"{self.schema_name}.{self.table_name}"

    def _serialize_value(self, column: str, value: Any, *, is_sqlite: bool) -> Any:
        """Converte valores Python/Pydantic para tipos aceitos pelo driver SQL."""
        if value is None:
            return None
        if isinstance(value, Enum):
            value = value.value
        if column in self.numeric_int_columns:
            return int(normalize_cpf(value))
        if is_sqlite:
            if column in self.array_columns and isinstance(value, (list, tuple)):
                return json.dumps(list(value), ensure_ascii=False)
            if isinstance(value, (date, datetime)):
                return value.isoformat()
        return value

    def _serialize_mapping(self, data: dict[str, Any], *, is_sqlite: bool) -> dict[str, Any]:
        """Serializa todos os campos de um dicionário de parâmetros."""
        return {
            col: self._serialize_value(col, val, is_sqlite=is_sqlite)
            for col, val in data.items()
        }

    def _pk_where_and_params(
        self,
        entity_id: Any,
        *,
        is_sqlite: bool,
        prefix: str = "_pk_",
    ) -> tuple[str, dict[str, Any]]:
        """Monta cláusula WHERE parametrizada para chave primária simples ou composta."""
        if len(self.pk_columns) == 1:
            raw_values: tuple[Any, ...] = (entity_id,)
        else:
            if not isinstance(entity_id, Sequence) or isinstance(entity_id, (str, bytes)):
                raise ValueError(
                    f"Chave primária composta esperada para {self.table_name}: {self.pk_columns}."
                )
            raw_values = tuple(entity_id)

        if len(raw_values) != len(self.pk_columns):
            raise ValueError(
                f"Esperados {len(self.pk_columns)} valores de PK para {self.table_name}, "
                f"recebidos {len(raw_values)}."
            )

        conditions = [f"{col} = :{prefix}{col}" for col in self.pk_columns]
        params = {
            f"{prefix}{col}": self._serialize_value(col, val, is_sqlite=is_sqlite)
            for col, val in zip(self.pk_columns, raw_values)
        }
        return " AND ".join(conditions), params

    def _map_row(self, row: RowMapping | None) -> ModelT | None:
        """Converte uma linha do banco no modelo Pydantic correspondente."""
        if row is None:
            return None
        return self.model_class.model_validate(dict(row))

    def _columns_sql(self) -> str:
        """Retorna a lista de colunas permitidas para SELECT/RETURNING."""
        return ", ".join(self.columns)

    def create(
        self,
        data: CreateT | ModelT,
        *,
        session: Session | None = None,
    ) -> ModelT:
        """Insere um registro com query parametrizada e retorna a linha via RETURNING."""
        payload = data.model_dump()
        insert_cols = [
            col
            for col in self.columns
            if col in payload
            and not (col in self.exclude_none_on_create and payload[col] is None)
        ]
        if not insert_cols:
            raise ValueError(f"Nenhuma coluna válida informada para inserir em {self.table_name}.")

        with self._session_scope(session) as active_session:
            is_sqlite = self._is_sqlite(active_session)
            table_ref = self._qualified_table(active_session)
            cols_sql = ", ".join(insert_cols)
            placeholders_sql = ", ".join(f":{col}" for col in insert_cols)
            stmt = text(
                f"INSERT INTO {table_ref} ({cols_sql}) "
                f"VALUES ({placeholders_sql}) "
                f"RETURNING {self._columns_sql()}"
            )
            params = self._serialize_mapping(
                {col: payload[col] for col in insert_cols},
                is_sqlite=is_sqlite,
            )
            row = active_session.execute(stmt, params).mappings().first()
            created = self._map_row(row)
            assert created is not None
            return created

    def list_all(
        self,
        *,
        limit: int | None = None,
        offset: int = 0,
        session: Session | None = None,
    ) -> list[ModelT]:
        """Lista os registros ordenados pela chave primária, com paginação opcional."""
        if limit is not None and limit < 0:
            raise ValueError("limit deve ser maior ou igual a zero.")
        if offset < 0:
            raise ValueError("offset deve ser maior ou igual a zero.")

        order_sql = ", ".join(self.pk_columns)
        with self._session_scope(session) as active_session:
            table_ref = self._qualified_table(active_session)
            query_parts = [
                f"SELECT {self._columns_sql()} FROM {table_ref} ORDER BY {order_sql}"
            ]
            params: dict[str, Any] = {}
            if limit is not None:
                query_parts.append("LIMIT :_limit")
                params["_limit"] = limit
            elif offset > 0 and self._is_sqlite(active_session):
                # SQLite exige LIMIT antes de OFFSET.
                query_parts.append("LIMIT -1")
            if offset > 0:
                query_parts.append("OFFSET :_offset")
                params["_offset"] = offset

            stmt = text(" ".join(query_parts))
            rows = active_session.execute(stmt, params).mappings().all()
            return [self.model_class.model_validate(dict(row)) for row in rows]

    def get_by_id(
        self,
        entity_id: IdT,
        *,
        session: Session | None = None,
    ) -> ModelT | None:
        """Busca um registro pela chave primária."""
        with self._session_scope(session) as active_session:
            is_sqlite = self._is_sqlite(active_session)
            table_ref = self._qualified_table(active_session)
            where_sql, params = self._pk_where_and_params(entity_id, is_sqlite=is_sqlite)
            stmt = text(
                f"SELECT {self._columns_sql()} FROM {table_ref} WHERE {where_sql}"
            )
            row = active_session.execute(stmt, params).mappings().first()
            return self._map_row(row)

    def update(
        self,
        entity_id: IdT,
        data: UpdateT,
        *,
        session: Session | None = None,
    ) -> ModelT | None:
        """Atualiza campos informados de um registro e retorna via RETURNING."""
        changes = data.model_dump(exclude_unset=True)
        valid_columns = set(self.columns)
        unknown_columns = [col for col in changes if col not in valid_columns]
        if unknown_columns:
            raise ValueError(f"Colunas desconhecidas para atualização: {unknown_columns}")

        if not changes:
            return self.get_by_id(entity_id, session=session)

        with self._session_scope(session) as active_session:
            is_sqlite = self._is_sqlite(active_session)
            table_ref = self._qualified_table(active_session)
            where_sql, pk_params = self._pk_where_and_params(entity_id, is_sqlite=is_sqlite)
            set_clauses = ", ".join(f"{col} = :{col}" for col in changes)
            stmt = text(
                f"UPDATE {table_ref} "
                f"SET {set_clauses} "
                f"WHERE {where_sql} "
                f"RETURNING {self._columns_sql()}"
            )
            params = {
                **self._serialize_mapping(changes, is_sqlite=is_sqlite),
                **pk_params,
            }
            row = active_session.execute(stmt, params).mappings().first()
            return self._map_row(row)

    def delete(
        self,
        entity_id: IdT,
        *,
        session: Session | None = None,
    ) -> ModelT | None:
        """Remove um registro pela chave primária e retorna os dados removidos via RETURNING."""
        with self._session_scope(session) as active_session:
            is_sqlite = self._is_sqlite(active_session)
            table_ref = self._qualified_table(active_session)
            where_sql, params = self._pk_where_and_params(entity_id, is_sqlite=is_sqlite)
            stmt = text(
                f"DELETE FROM {table_ref} "
                f"WHERE {where_sql} "
                f"RETURNING {self._columns_sql()}"
            )
            row = active_session.execute(stmt, params).mappings().first()
            return self._map_row(row)
