"""Repositórios PyMongo para as coleções da Parte 2 (usuarios, cursos, estudantes, vinculos)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel
from pymongo import ASCENDING
from pymongo.errors import DuplicateKeyError, WriteError

from src.domain.models_nosql import (
    CursoNoSQL,
    EstudanteNoSQL,
    UsuarioNoSQL,
    VinculoNoSQL,
)
from src.infrastructure.mongo_connection import MongoConnection

ModelT = TypeVar("ModelT", bound=BaseModel)


class RepositoryDuplicateError(Exception):
    """Erro de chave duplicada detectado na camada de persistência MongoDB."""


class RepositorySchemaError(Exception):
    """Erro de validação BSON ($jsonSchema) detectado pelo servidor MongoDB."""


def _serialize_for_mongo(payload: dict[str, Any]) -> dict[str, Any]:
    """Converte tipos Python (ex: date) para formatos compatíveis com BSON/PyMongo."""
    serialized: dict[str, Any] = {}
    for key, value in payload.items():
        if value is None:
            continue
        if isinstance(value, (date, datetime)):
            serialized[key] = value.isoformat()
        else:
            serialized[key] = value
    return serialized


def _deserialize_doc(doc: dict[str, Any]) -> dict[str, Any]:
    """Converte _id ObjectId para campo id string mantendo os campos originais."""
    copied = dict(doc)
    raw_id = copied.pop("_id", None)
    if raw_id is not None:
        copied["id"] = str(raw_id)
    return copied


class BaseNoSQLRepository(Generic[ModelT]):
    """Repositório base genérico para coleções MongoDB com chave de negócio única."""

    collection_name: str
    key_field: str
    model_cls: type[ModelT]

    def __init__(self, connection: MongoConnection) -> None:
        self.connection = connection

    @property
    def collection(self) -> Any:
        return self.connection.get_collection(self.collection_name)

    def create(self, payload: BaseModel) -> ModelT:
        doc = _serialize_for_mongo(payload.model_dump())
        try:
            self.collection.insert_one(doc)
        except DuplicateKeyError as exc:
            raise RepositoryDuplicateError(str(exc)) from exc
        except WriteError as exc:
            raise RepositorySchemaError(str(exc)) from exc
        created = self.get_by_key(doc[self.key_field])
        assert created is not None
        return created

    def list_all(self, *, limit: int | None = None, offset: int = 0) -> list[ModelT]:
        cursor = self.collection.find().sort(self.key_field, ASCENDING)
        if offset > 0:
            cursor = cursor.skip(offset)
        if limit is not None and limit > 0:
            cursor = cursor.limit(limit)
        return [self.model_cls.model_validate(_deserialize_doc(doc)) for doc in cursor]

    def get_by_key(self, key_value: str) -> ModelT | None:
        doc = self.collection.find_one({self.key_field: key_value})
        if doc is None:
            return None
        return self.model_cls.model_validate(_deserialize_doc(doc))

    def find_one(self, filters: dict[str, Any]) -> ModelT | None:
        doc = self.collection.find_one(filters)
        if doc is None:
            return None
        return self.model_cls.model_validate(_deserialize_doc(doc))

    def count(self, filters: dict[str, Any] | None = None) -> int:
        return int(self.collection.count_documents(filters or {}))

    def update(self, key_value: str, payload: BaseModel) -> ModelT | None:
        raw_changes = payload.model_dump(exclude_unset=True)
        set_fields: dict[str, Any] = {}
        unset_fields: dict[str, str] = {}
        for field_name, value in raw_changes.items():
            if value is None:
                unset_fields[field_name] = ""
            elif isinstance(value, (date, datetime)):
                set_fields[field_name] = value.isoformat()
            else:
                set_fields[field_name] = value

        update_doc: dict[str, Any] = {}
        if set_fields:
            update_doc["$set"] = set_fields
        if unset_fields:
            update_doc["$unset"] = unset_fields

        if not update_doc:
            return self.get_by_key(key_value)

        try:
            result = self.collection.update_one({self.key_field: key_value}, update_doc)
        except DuplicateKeyError as exc:
            raise RepositoryDuplicateError(str(exc)) from exc
        except WriteError as exc:
            raise RepositorySchemaError(str(exc)) from exc

        if result.matched_count == 0:
            return None
        return self.get_by_key(key_value)

    def delete(self, key_value: str) -> ModelT | None:
        existing = self.get_by_key(key_value)
        if existing is None:
            return None
        self.collection.delete_one({self.key_field: key_value})
        return existing


class UsuarioNoSQLRepository(BaseNoSQLRepository[UsuarioNoSQL]):
    collection_name = "usuarios"
    key_field = "cpf"
    model_cls = UsuarioNoSQL


class CursoNoSQLRepository(BaseNoSQLRepository[CursoNoSQL]):
    collection_name = "cursos"
    key_field = "codigo"
    model_cls = CursoNoSQL


class EstudanteNoSQLRepository(BaseNoSQLRepository[EstudanteNoSQL]):
    collection_name = "estudantes"
    key_field = "matricula"
    model_cls = EstudanteNoSQL


class VinculoNoSQLRepository(BaseNoSQLRepository[VinculoNoSQL]):
    collection_name = "vinculos"
    key_field = "id_vinculo"
    model_cls = VinculoNoSQL
