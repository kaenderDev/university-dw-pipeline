"""Validadores $jsonSchema e índices únicos para garantir restrições relacionais no MongoDB."""

from __future__ import annotations

from typing import Any

from pymongo import ASCENDING
from pymongo.errors import OperationFailure

from src.domain.models_nosql import (
    GRAU_VALUES,
    NIVEL_VALUES,
    STATUS_VINCULO_VALUES,
    TURNO_VALUES,
)
from src.repositories.nosql.catalog_schemas import CATALOG_INDEXES, CATALOG_SCHEMAS

CORE_COLLECTION_SCHEMAS: dict[str, dict[str, Any]] = {
    "usuarios": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["cpf", "nome"],
            "properties": {
                "cpf": {
                    "bsonType": "string",
                    "pattern": "^[0-9]{1,13}$",
                    "description": "CPF obrigatório contendo apenas dígitos (até 13 posições).",
                },
                "nome": {
                    "bsonType": "string",
                    "minLength": 1,
                    "maxLength": 100,
                },
                "login": {"bsonType": ["string", "null"], "maxLength": 45},
            },
        }
    },
    "cursos": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["codigo", "nome", "turno"],
            "properties": {
                "codigo": {"bsonType": "string", "minLength": 1, "maxLength": 20},
                "nome": {"bsonType": "string", "minLength": 1, "maxLength": 100},
                "grau": {"enum": [*GRAU_VALUES, None]},
                "turno": {"enum": list(TURNO_VALUES)},
                "nivel": {"enum": [*NIVEL_VALUES, None]},
            },
        }
    },
    "estudantes": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["matricula", "usuario_cpf", "ano_ingresso"],
            "properties": {
                "matricula": {"bsonType": "string", "minLength": 1, "maxLength": 7},
                "usuario_cpf": {"bsonType": "string", "pattern": "^[0-9]{1,13}$"},
                "mc": {"bsonType": ["double", "int", "null"], "minimum": 0, "maximum": 10},
                "ano_ingresso": {"bsonType": "int", "minimum": 1950, "maximum": 2100},
            },
        }
    },
    "vinculos": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["id_vinculo", "estudante_matricula", "curso_codigo", "status"],
            "properties": {
                "id_vinculo": {"bsonType": "string", "minLength": 1, "maxLength": 30},
                "estudante_matricula": {"bsonType": "string", "minLength": 1, "maxLength": 7},
                "curso_codigo": {"bsonType": "string", "minLength": 1, "maxLength": 20},
                "status": {"enum": list(STATUS_VINCULO_VALUES)},
            },
        }
    },
}

CORE_COLLECTION_INDEXES: dict[str, list[dict[str, Any]]] = {
    "usuarios": [
        {"keys": [("cpf", ASCENDING)], "unique": True, "name": "uq_usuario_cpf"},
        {
            "keys": [("login", ASCENDING)],
            "unique": True,
            "sparse": True,
            "name": "uq_usuario_login",
        },
    ],
    "cursos": [
        {"keys": [("codigo", ASCENDING)], "unique": True, "name": "uq_curso_codigo"},
        # UNIQUE(nome, turno, campus, nivel) do Postgres. Só vale quando campus e nivel existem,
        # porque no SQL uma tupla com NULL nunca é considerada repetida.
        {
            "keys": [
                ("nome", ASCENDING),
                ("turno", ASCENDING),
                ("campus", ASCENDING),
                ("nivel", ASCENDING),
            ],
            "unique": True,
            "name": "uq_curso_nome_turno_campus_nivel",
            "partialFilterExpression": {"campus": {"$exists": True}, "nivel": {"$exists": True}},
        },
    ],
    "estudantes": [
        {"keys": [("matricula", ASCENDING)], "unique": True, "name": "uq_estudante_matricula"},
        {"keys": [("usuario_cpf", ASCENDING)], "unique": True, "name": "uq_estudante_usuario_cpf"},
    ],
    "vinculos": [
        {"keys": [("id_vinculo", ASCENDING)], "unique": True, "name": "uq_vinculo_id"},
        {
            "keys": [("estudante_matricula", ASCENDING), ("curso_codigo", ASCENDING)],
            "unique": True,
            "name": "uq_vinculo_estudante_curso",
        },
        # Índice de busca da FK vinculos.curso_codigo (a checagem de RESTRICT consulta por ele).
        {"keys": [("curso_codigo", ASCENDING)], "name": "ix_vinculo_curso"},
    ],
}


# As 16 coleções: as 4 do CRUD da Parte 2 mais as 12 do restante do script universidade.
COLLECTION_SCHEMAS: dict[str, dict[str, Any]] = {**CORE_COLLECTION_SCHEMAS, **CATALOG_SCHEMAS}
COLLECTION_INDEXES: dict[str, list[dict[str, Any]]] = {**CORE_COLLECTION_INDEXES, **CATALOG_INDEXES}


def ensure_collections_and_indexes(database: Any, *, is_mock: bool = False) -> None:
    """Aplica validadores $jsonSchema e índices únicos nas 16 coleções.

    No MongoDB real o validador entra por ``create_collection``/``collMod``. O mock em memória
    também aplica o ``$jsonSchema`` (``is_mock`` só indica que o ``collMod`` é dispensável).
    """
    if hasattr(database, "list_collection_names"):
        existing = set(database.list_collection_names())
        for coll_name, validator in COLLECTION_SCHEMAS.items():
            if coll_name not in existing:
                try:
                    database.create_collection(coll_name, validator=validator)
                except OperationFailure:
                    # Fallback seguro caso permissões de criação explícita sejam restritas
                    pass
            elif not is_mock:
                try:
                    database.command({"collMod": coll_name, "validator": validator})
                except OperationFailure:
                    pass
            else:
                database.create_collection(coll_name, validator=validator)

    for coll_name, specs in COLLECTION_INDEXES.items():
        collection = database[coll_name]
        for spec in specs:
            options: dict[str, Any] = {
                "unique": spec.get("unique", False),
                "name": spec.get("name"),
            }
            # O MongoDB não aceita sparse junto com partialFilterExpression: só repassa quando é True.
            if spec.get("sparse"):
                options["sparse"] = True
            if spec.get("partialFilterExpression"):
                options["partialFilterExpression"] = spec["partialFilterExpression"]
            collection.create_index(spec["keys"], **options)


def get_constraints_summary() -> dict[str, Any]:
    """Retorna descrição das 3 camadas de defesa configuradas para o NoSQL."""
    return {
        "layers": [
            {
                "layer": "1. Camada de Domínio (Pydantic)",
                "description": "Valida Not Null, tipos, CPF numérico, MC entre 0 e 10 e enums de domínio.",
            },
            {
                "layer": "2. Camada de Serviço (NoSQLService)",
                "description": "Garante integridade referencial cruzada (FKs) e bloqueia remoção com dependentes (ON DELETE RESTRICT).",
            },
            {
                "layer": "3. SGBD MongoDB ($jsonSchema + Índices Únicos)",
                "description": "Aplica Unique Indexes em chaves primárias/únicas e validação BSON nativa ($jsonSchema).",
            },
        ],
        "collections": {
            name: {
                "required": schema["$jsonSchema"]["required"],
                "unique_indexes": [idx["name"] for idx in COLLECTION_INDEXES[name]],
            }
            for name, schema in COLLECTION_SCHEMAS.items()
        },
    }
