"""Validadores ``$jsonSchema`` e índices das 12 coleções restantes da Parte 2.

Seguem o mesmo padrão das 4 coleções de ``mongo_schema_validators.py``:
- ``required``    -> NOT NULL (e as colunas da chave primária);
- ``enum``/``minimum``/``maximum``/``pattern``/``maxLength`` -> domínio e CHECK;
- índices ``unique`` -> PRIMARY KEY e UNIQUE (nos compostos e anuláveis usamos
  ``partialFilterExpression``, para imitar o UNIQUE do SQL, que não compara NULL com NULL).

A integridade referencial (FOREIGN KEY) não existe no motor do MongoDB e fica em
``foreign_keys.py`` + ``src/services/nosql_integrity.py``.
"""

from __future__ import annotations

from typing import Any

from pymongo import ASCENDING

from src.domain.models_nosql_catalog import (
    ANO_MAX,
    ANO_MIN,
    CREDITOS_MAX,
    CREDITOS_MIN,
    FORMACAO_VALUES,
    JORNADA_VALUES,
    NOTA_MAX,
    NOTA_MIN,
    SEMESTRE_MAX,
    SEMESTRE_MIN,
)

_INT = ["int", "long"]
_NUMBER = ["double", "int", "long"]
_DATE_ISO = {"bsonType": "string", "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"}
_CPF = {"bsonType": "string", "pattern": r"^[0-9]{1,13}$"}


def _str(max_length: int) -> dict[str, Any]:
    return {"bsonType": "string", "minLength": 1, "maxLength": max_length}


def _schema(required: list[str], properties: dict[str, Any]) -> dict[str, Any]:
    """Monta o $jsonSchema fechado: só as colunas da tabela são aceitas (mais o _id)."""
    return {
        "$jsonSchema": {
            "bsonType": "object",
            "required": required,
            "additionalProperties": False,
            "properties": {"_id": {}, **properties},
        }
    }


CATALOG_SCHEMAS: dict[str, dict[str, Any]] = {
    "departamentos": _schema(
        ["cod_depto", "nome"],
        {
            "cod_depto": _str(5),
            "nome": _str(50),
            "chefe": _str(7),
            "orcamento": {"bsonType": _NUMBER, "minimum": 0, "exclusiveMinimum": True},
            "comissal": {"bsonType": _NUMBER},
        },
    ),
    "professores": _schema(
        ["mat_professor"],
        {
            "mat_professor": _str(7),
            "cpf": _CPF,
            "departamento": _str(5),
            "formacao": {"enum": list(FORMACAO_VALUES)},
            "data_admissao": _DATE_ISO,
            "tipo_jornada_trabalho": {"enum": list(JORNADA_VALUES)},
            "salario": {"bsonType": _NUMBER},
        },
    ),
    "disciplinas": _schema(
        ["cod_disc", "nome"],
        {
            "cod_disc": _str(8),
            "nome": _str(40),
            "pre_req": _str(8),
            "creditos": {"bsonType": _INT, "minimum": CREDITOS_MIN, "maximum": CREDITOS_MAX},
            "depto_responsavel": _str(5),
        },
    ),
    "semestres": _schema(
        ["ano", "semestre"],
        {
            "ano": {"bsonType": _INT, "minimum": ANO_MIN, "maximum": ANO_MAX},
            "semestre": {"bsonType": _INT, "minimum": SEMESTRE_MIN, "maximum": SEMESTRE_MAX},
            "data_inicio": _DATE_ISO,
            "data_fom": _DATE_ISO,
        },
    ),
    "turmas": _schema(
        ["id_turma", "cod_disc"],
        {
            "id_turma": {"bsonType": _INT, "minimum": 1},
            "cod_disc": _str(8),
            "numero": {"bsonType": _INT, "minimum": 1},
            "ano": {"bsonType": _INT, "minimum": ANO_MIN, "maximum": ANO_MAX},
            "semestre": {"bsonType": _INT, "minimum": SEMESTRE_MIN, "maximum": SEMESTRE_MAX},
        },
    ),
    "leciona": _schema(
        ["id_turma", "mat_professor"],
        {
            "id_turma": {"bsonType": _INT, "minimum": 1},
            "mat_professor": _str(7),
        },
    ),
    "cursa": _schema(
        ["mat_estudante", "id_turma"],
        {
            "mat_estudante": _str(7),
            "id_turma": {"bsonType": _INT, "minimum": 1},
            "nota": {"bsonType": _NUMBER, "minimum": NOTA_MIN, "maximum": NOTA_MAX},
        },
    ),
    "projetos": _schema(
        ["id_projeto"],
        {
            "id_projeto": {"bsonType": _INT, "minimum": 1},
            "descricao": {"bsonType": "string"},
        },
    ),
    "planos": _schema(
        ["mat_estudante", "ano"],
        {
            "id_projeto": {"bsonType": _INT, "minimum": 1},
            "mat_professor": _str(7),
            "mat_estudante": _str(7),
            "ano": {"bsonType": _INT, "minimum": ANO_MIN, "maximum": ANO_MAX},
        },
    ),
    "salas": _schema(
        ["id_sala"],
        {
            "id_sala": {"bsonType": _INT, "minimum": 1},
            "descricao": {"bsonType": "string"},
        },
    ),
    "horarios": _schema(
        ["id_horario", "dia", "slot"],
        {
            "id_horario": {"bsonType": _INT, "minimum": 1},
            "dia": _str(15),
            "slot": {"bsonType": _INT},
        },
    ),
    "alocacoes": _schema(
        ["id_turma", "id_horario"],
        {
            "id_turma": {"bsonType": _INT, "minimum": 1},
            "id_horario": {"bsonType": _INT, "minimum": 1},
            "id_sala": {"bsonType": _INT, "minimum": 1},
        },
    ),
}


def _unique(keys: list[str], name: str, *, partial: list[str] | None = None) -> dict[str, Any]:
    spec: dict[str, Any] = {
        "keys": [(key, ASCENDING) for key in keys],
        "unique": True,
        "name": name,
    }
    if partial:
        spec["partialFilterExpression"] = {field: {"$exists": True} for field in partial}
    return spec


def _lookup(keys: list[str], name: str) -> dict[str, Any]:
    """Índice comum (não único) nas colunas de FK, para a checagem de dependentes não varrer a coleção."""
    return {"keys": [(key, ASCENDING) for key in keys], "name": name}


CATALOG_INDEXES: dict[str, list[dict[str, Any]]] = {
    "departamentos": [
        _unique(["cod_depto"], "uq_departamento_cod_depto"),
        _lookup(["chefe"], "ix_departamento_chefe"),
    ],
    "professores": [
        _unique(["mat_professor"], "uq_professor_mat"),
        _unique(["cpf"], "uq_professor_cpf", partial=["cpf"]),
        _lookup(["departamento"], "ix_professor_departamento"),
    ],
    "disciplinas": [
        _unique(["cod_disc"], "uq_disciplina_cod_disc"),
        _lookup(["pre_req"], "ix_disciplina_pre_req"),
        _lookup(["depto_responsavel"], "ix_disciplina_depto"),
    ],
    "semestres": [
        _unique(["ano", "semestre"], "uq_semestre_ano_semestre"),
    ],
    "turmas": [
        _unique(["id_turma"], "uq_turma_id"),
        _unique(
            ["cod_disc", "numero", "semestre", "ano"],
            "uq_turma_disc_numero_semestre_ano",
            partial=["numero", "semestre", "ano"],
        ),
        _lookup(["cod_disc"], "ix_turma_cod_disc"),
        _lookup(["ano", "semestre"], "ix_turma_ano_semestre"),
    ],
    "leciona": [
        _unique(["id_turma", "mat_professor"], "uq_leciona_turma_professor"),
        _lookup(["mat_professor"], "ix_leciona_professor"),
    ],
    "cursa": [
        _unique(["mat_estudante", "id_turma"], "uq_cursa_estudante_turma"),
        _lookup(["id_turma"], "ix_cursa_turma"),
    ],
    "projetos": [
        _unique(["id_projeto"], "uq_projeto_id"),
    ],
    "planos": [
        _unique(["mat_estudante", "ano"], "uq_plano_estudante_ano"),
        _lookup(["id_projeto"], "ix_plano_projeto"),
        _lookup(["mat_professor"], "ix_plano_professor"),
    ],
    "salas": [
        _unique(["id_sala"], "uq_sala_id"),
    ],
    "horarios": [
        _unique(["id_horario"], "uq_horario_id"),
    ],
    "alocacoes": [
        _unique(["id_turma", "id_horario"], "uq_alocacao_turma_horario"),
        _unique(["id_horario", "id_sala"], "uq_alocacao_horario_sala", partial=["id_sala"]),
        _lookup(["id_horario"], "ix_alocacao_horario"),
        _lookup(["id_sala"], "ix_alocacao_sala"),
    ],
}
