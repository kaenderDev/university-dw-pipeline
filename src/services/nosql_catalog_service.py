"""CRUD genérico das 12 coleções restantes da Parte 2, com as 3 camadas de restrição.

1. Domínio (Pydantic, ``models_nosql_catalog.py``): NOT NULL, tipos, enums, faixas, CHECK.
2. Serviço (este módulo + ``nosql_integrity.py``): FOREIGN KEY e ON DELETE.
3. MongoDB (``catalog_schemas.py``): ``$jsonSchema`` e índices únicos (PRIMARY KEY / UNIQUE).

As 4 coleções do CRUD principal (usuarios, estudantes, cursos, vinculos) continuam no
``NoSQLService``; ao remover documentos delas, ele também aplica as FKs que vêm destas 12.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ValidationError
from pymongo.errors import DuplicateKeyError, WriteError

from src.domain.models_nosql_catalog import (
    CATALOG_KEY_FIELDS,
    CATALOG_MODELS,
    to_document,
)
from src.infrastructure.mongo_connection import MongoConnection
from src.repositories.nosql.mongo_schema_validators import ensure_collections_and_indexes
from src.services.nosql_errors import (
    NoSQLDomainError,
    NoSQLIntegrityError,
    NoSQLNotFoundError,
)
from src.services.nosql_integrity import ReferentialIntegrity


def _strip_id(document: dict[str, Any]) -> dict[str, Any]:
    copied = dict(document)
    copied.pop("_id", None)
    return copied


class CatalogService:
    """Insert, leitura, update e delete com restrições para as coleções do catálogo."""

    def __init__(
        self,
        connection: MongoConnection,
        *,
        integrity: ReferentialIntegrity | None = None,
        ensure_constraints: bool = True,
    ) -> None:
        self.connection = connection
        self.integrity = integrity or ReferentialIntegrity(connection)
        if ensure_constraints:
            ensure_collections_and_indexes(
                connection.get_database(), is_mock=connection.is_local_fallback
            )

    # ------------------------------------------------------------------ utilidades

    @staticmethod
    def collections() -> list[str]:
        return list(CATALOG_MODELS)

    def _model(self, collection: str) -> type[BaseModel]:
        try:
            return CATALOG_MODELS[collection]
        except KeyError as exc:
            raise NoSQLNotFoundError(
                f"Coleção '{collection}' não pertence ao catálogo. Opções: {', '.join(CATALOG_MODELS)}."
            ) from exc

    def _mongo(self, collection: str) -> Any:
        return self.connection.get_collection(collection)

    def _validate(self, collection: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Camada 1: valida com o modelo Pydantic e devolve o documento pronto para o BSON."""
        model_cls = self._model(collection)
        try:
            model = model_cls.model_validate(payload)
        except ValidationError as exc:
            first = exc.errors()[0]
            where = ".".join(str(part) for part in first["loc"]) or None
            raise NoSQLDomainError(
                f"Domínio violado em '{collection}': {first['msg']}",
                field=where,
                constraint="Pydantic (NOT NULL / domínio / CHECK)",
            ) from exc
        return to_document(model)

    def _key_filter(self, collection: str, document: dict[str, Any]) -> dict[str, Any]:
        return {name: document[name] for name in CATALOG_KEY_FIELDS[collection]}

    def key_of(self, collection: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Valida o payload (camada 1) e devolve o filtro da chave de negócio dele."""
        return self._key_filter(collection, self._validate(collection, payload))

    def expected_document(self, collection: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Documento que seria gravado para o payload (após a validação da camada 1)."""
        return self._validate(collection, payload)

    # ------------------------------------------------------------------ CRUD

    def exists(self, collection: str, key: dict[str, Any]) -> bool:
        self._model(collection)
        return self._mongo(collection).find_one(key) is not None

    def insert(self, collection: str, payload: dict[str, Any]) -> dict[str, Any]:
        document = self._validate(collection, payload)
        self.integrity.check_references(collection, document)
        try:
            self._mongo(collection).insert_one(dict(document))
        except DuplicateKeyError as exc:
            raise NoSQLIntegrityError(
                f"Chave duplicada em '{collection}': {self._key_filter(collection, document)}.",
                constraint="PRIMARY KEY / UNIQUE (índice único do MongoDB)",
                suggestion="Use outra chave ou atualize o documento existente.",
            ) from exc
        except WriteError as exc:
            raise NoSQLDomainError(
                f"Documento rejeitado pelo $jsonSchema de '{collection}': {exc}",
                constraint="MongoDB $jsonSchema",
            ) from exc
        return document

    def get(self, collection: str, key: dict[str, Any]) -> dict[str, Any] | None:
        self._model(collection)
        found = self._mongo(collection).find_one(key)
        return _strip_id(found) if found else None

    def list_all(self, collection: str, *, limit: int | None = None, offset: int = 0) -> list[dict[str, Any]]:
        self._model(collection)
        cursor = self._mongo(collection).find()
        sort_fields = [(name, 1) for name in CATALOG_KEY_FIELDS[collection]]
        cursor = cursor.sort(sort_fields)
        if offset > 0:
            cursor = cursor.skip(offset)
        if limit is not None and limit > 0:
            cursor = cursor.limit(limit)
        return [_strip_id(doc) for doc in cursor]

    def count(self, collection: str) -> int:
        self._model(collection)
        return int(self._mongo(collection).count_documents({}))

    def update(self, collection: str, key: dict[str, Any], changes: dict[str, Any]) -> dict[str, Any]:
        """Atualiza campos de um documento. Os campos da chave de negócio são imutáveis."""
        self._model(collection)
        current = self._mongo(collection).find_one(key)
        if current is None:
            raise NoSQLNotFoundError(f"Documento {key} não encontrado em '{collection}'.")

        key_fields = CATALOG_KEY_FIELDS[collection]
        for name in key_fields:
            if name in changes and changes[name] != current.get(name):
                raise NoSQLIntegrityError(
                    f"A chave '{name}' de '{collection}' não pode ser alterada.",
                    field=name,
                    constraint="PRIMARY KEY imutável (substitui ON UPDATE CASCADE)",
                    suggestion="Remova o documento e insira outro com a nova chave.",
                )

        merged = {**_strip_id(current), **changes}
        merged = {name: value for name, value in merged.items() if value is not None}
        document = self._validate(collection, merged)
        self.integrity.check_references(collection, document)

        update_doc: dict[str, Any] = {"$set": document}
        removed = [name for name in current if name != "_id" and name not in document]
        if removed:
            update_doc["$unset"] = {name: "" for name in removed}
        try:
            self._mongo(collection).update_one({"_id": current["_id"]}, update_doc)
        except DuplicateKeyError as exc:
            raise NoSQLIntegrityError(
                f"Violação de unicidade ao atualizar '{collection}'.",
                constraint="UNIQUE (índice único do MongoDB)",
            ) from exc
        except WriteError as exc:
            raise NoSQLDomainError(
                f"Atualização rejeitada pelo $jsonSchema de '{collection}': {exc}",
                constraint="MongoDB $jsonSchema",
            ) from exc
        return document

    def delete(self, collection: str, key: dict[str, Any]) -> dict[str, int]:
        """Remove o documento aplicando ON DELETE (RESTRICT, CASCADE ou SET NULL).

        Retorna quantos documentos foram removidos por coleção (o raiz mais as cascatas).
        """
        self._model(collection)
        plan = self.integrity.delete(collection, key)
        if plan is None:
            raise NoSQLNotFoundError(f"Documento {key} não encontrado em '{collection}'.")
        return plan.summary()
