"""Modelos Pydantic das 12 coleções restantes da Parte 2 (MongoDB).

Junto com ``models_nosql.py`` (usuarios, cursos, estudantes, vinculos) cobrem as 16 tabelas
do script ``universidade``. Os nomes dos campos seguem as colunas do Postgres (por exemplo
``mat_professor`` e ``cod_disc``), porque o ETL da Parte 3 lê estas coleções e junta com o
banco relacional pelas mesmas chaves naturais.

Convenções (iguais às das 4 coleções já existentes):
- datas são gravadas como string ISO ``YYYY-MM-DD``;
- campos nulos são omitidos do documento (ausente = NULL);
- a chave de negócio é protegida por índice único, e o ``_id`` continua sendo o ObjectId.
"""

from __future__ import annotations

from datetime import date
from functools import partial
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from src.domain.models_sql import (
    CodDeptoStr,
    CodDiscStr,
    CpfStr,
    MatriculaStr,
    TipoFormacao,
    TipoJornada,
    _clean_non_empty_str,
)

DescricaoStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="Descrição", max_length=10_000)),
]
NomeDeptoStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="Nome do departamento", max_length=50)),
]
NomeDisciplinaStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="Nome da disciplina", max_length=40)),
]
DiaStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="Dia", max_length=15)),
]

FORMACAO_VALUES: tuple[str, ...] = tuple(item.value for item in TipoFormacao)
JORNADA_VALUES: tuple[str, ...] = tuple(item.value for item in TipoJornada)

ANO_MIN, ANO_MAX = 1950, 2100
SEMESTRE_MIN, SEMESTRE_MAX = 0, 4
NOTA_MIN, NOTA_MAX = 0.0, 10.0
CREDITOS_MIN, CREDITOS_MAX = 1, 11


class _CatalogModel(BaseModel):
    """Base: rejeita campos desconhecidos (a tabela relacional tem colunas fixas)."""

    model_config = ConfigDict(extra="forbid", use_enum_values=True)


class DepartamentoNoSQL(_CatalogModel):
    """Coleção departamentos (tabela departamento)."""

    cod_depto: CodDeptoStr
    nome: NomeDeptoStr
    chefe: MatriculaStr | None = None
    orcamento: float | None = Field(default=None, gt=0)
    comissal: float | None = None


class ProfessorNoSQL(_CatalogModel):
    """Coleção professores (tabela professor)."""

    mat_professor: MatriculaStr
    cpf: CpfStr | None = None
    departamento: CodDeptoStr | None = None
    formacao: TipoFormacao | None = None
    data_admissao: date | None = None
    tipo_jornada_trabalho: TipoJornada | None = None
    salario: float | None = None


class DisciplinaNoSQL(_CatalogModel):
    """Coleção disciplinas (tabela disciplina)."""

    cod_disc: CodDiscStr
    nome: NomeDisciplinaStr
    pre_req: CodDiscStr | None = None
    creditos: int | None = Field(default=None, ge=CREDITOS_MIN, le=CREDITOS_MAX)
    depto_responsavel: CodDeptoStr | None = None


class SemestreNoSQL(_CatalogModel):
    """Coleção semestres (tabela semestre). ``data_fom`` mantém o nome da coluna original."""

    ano: int = Field(..., ge=ANO_MIN, le=ANO_MAX)
    semestre: int = Field(..., ge=SEMESTRE_MIN, le=SEMESTRE_MAX)
    data_inicio: date | None = None
    data_fom: date | None = None

    @model_validator(mode="after")
    def _validate_dates(self) -> SemestreNoSQL:
        if self.data_inicio and self.data_fom and self.data_fom < self.data_inicio:
            raise ValueError("data_fom não pode ser anterior a data_inicio.")
        return self


class TurmaNoSQL(_CatalogModel):
    """Coleção turmas (tabela turma)."""

    id_turma: int = Field(..., ge=1)
    cod_disc: CodDiscStr
    numero: int | None = Field(default=None, ge=1)
    ano: int | None = Field(default=None, ge=ANO_MIN, le=ANO_MAX)
    semestre: int | None = Field(default=None, ge=SEMESTRE_MIN, le=SEMESTRE_MAX)


class LecionaNoSQL(_CatalogModel):
    """Coleção leciona (tabela associativa turma x professor)."""

    id_turma: int = Field(..., ge=1)
    mat_professor: MatriculaStr


class CursaNoSQL(_CatalogModel):
    """Coleção cursa (tabela associativa estudante x turma, com a nota)."""

    mat_estudante: MatriculaStr
    id_turma: int = Field(..., ge=1)
    nota: float | None = Field(default=None, ge=NOTA_MIN, le=NOTA_MAX)


class ProjetoNoSQL(_CatalogModel):
    """Coleção projetos (tabela projeto)."""

    id_projeto: int = Field(..., ge=1)
    descricao: str | None = None


class PlanoNoSQL(_CatalogModel):
    """Coleção planos (tabela plano). A chave natural é (mat_estudante, ano)."""

    id_projeto: int | None = Field(default=None, ge=1)
    mat_professor: MatriculaStr | None = None
    mat_estudante: MatriculaStr
    ano: int = Field(..., ge=ANO_MIN, le=ANO_MAX)


class SalaNoSQL(_CatalogModel):
    """Coleção salas (tabela sala)."""

    id_sala: int = Field(..., ge=1)
    descricao: str | None = None


class HorarioNoSQL(_CatalogModel):
    """Coleção horarios (tabela horario)."""

    id_horario: int = Field(..., ge=1)
    dia: DiaStr
    slot: int = Field(...)


class AlocacaoNoSQL(_CatalogModel):
    """Coleção alocacoes (tabela alocacao). Chave natural: (id_turma, id_horario)."""

    id_turma: int = Field(..., ge=1)
    id_horario: int = Field(..., ge=1)
    id_sala: int | None = Field(default=None, ge=1)


CATALOG_MODELS: dict[str, type[BaseModel]] = {
    "departamentos": DepartamentoNoSQL,
    "professores": ProfessorNoSQL,
    "disciplinas": DisciplinaNoSQL,
    "semestres": SemestreNoSQL,
    "turmas": TurmaNoSQL,
    "leciona": LecionaNoSQL,
    "cursa": CursaNoSQL,
    "projetos": ProjetoNoSQL,
    "planos": PlanoNoSQL,
    "salas": SalaNoSQL,
    "horarios": HorarioNoSQL,
    "alocacoes": AlocacaoNoSQL,
}

# Campos que formam a chave de negócio (PK do script) de cada coleção.
CATALOG_KEY_FIELDS: dict[str, tuple[str, ...]] = {
    "departamentos": ("cod_depto",),
    "professores": ("mat_professor",),
    "disciplinas": ("cod_disc",),
    "semestres": ("ano", "semestre"),
    "turmas": ("id_turma",),
    "leciona": ("id_turma", "mat_professor"),
    "cursa": ("mat_estudante", "id_turma"),
    "projetos": ("id_projeto",),
    "planos": ("mat_estudante", "ano"),
    "salas": ("id_sala",),
    "horarios": ("id_horario",),
    "alocacoes": ("id_turma", "id_horario"),
}


def to_document(model: BaseModel) -> dict[str, Any]:
    """Converte o modelo em documento BSON: datas viram ISO e campos nulos são omitidos."""
    payload = model.model_dump(mode="json")
    return {key: value for key, value in payload.items() if value is not None}
