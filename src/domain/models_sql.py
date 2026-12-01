"""Modelos Pydantic para as entidades relacionais da Parte 1 (PostgreSQL)."""

from __future__ import annotations

import json
import re
from datetime import date
from decimal import Decimal
from enum import Enum
from functools import partial
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field


class TipoFormacao(str, Enum):
    """Domínio enumerado universidade.tipo_formacao."""

    GRADUACAO = "Graduação"
    ESPECIALIZACAO = "Especialização"
    MESTRADO = "Mestrado"
    DOUTORADO = "Doutorado"


class TipoJornada(str, Enum):
    """Domínio enumerado universidade.tipo_jornada."""

    VINTE_HORAS = "20h"
    QUARENTA_HORAS = "40h"
    DEDICACAO_EXCLUSIVA = "DE"


def normalize_cpf(value: Any) -> str:
    """Normaliza CPF vindo como str, int ou Decimal para dígitos (até 13 posições)."""
    if isinstance(value, bool):
        raise ValueError("CPF inválido: booleano não é permitido.")

    if isinstance(value, Decimal):
        if value != value.to_integral_value():
            raise ValueError("CPF deve conter apenas dígitos inteiros.")
        raw = str(int(value))
    elif isinstance(value, int):
        raw = str(value)
    elif isinstance(value, str):
        raw = re.sub(r"[.\-\s/]", "", value.strip())
    else:
        raise ValueError("CPF deve ser string, inteiro ou Decimal.")

    if not raw or not raw.isdigit():
        raise ValueError("CPF deve conter apenas dígitos numéricos.")
    if len(raw) > 13:
        raise ValueError("CPF deve ter no máximo 13 dígitos (NUMERIC(13)).")
    return raw


def _clean_non_empty_str(value: Any, *, field_name: str, max_length: int) -> str:
    """Valida string não vazia aplicando strip e limite de tamanho."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} deve ser uma string.")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} não pode ser vazio.")
    if len(cleaned) > max_length:
        raise ValueError(f"{field_name} deve ter no máximo {max_length} caracteres.")
    return cleaned


def _normalize_str_list(value: Any) -> list[str] | None:
    """Converte listas, arrays PostgreSQL em texto ou JSON (SQLite) para list[str]."""
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return []
        if stripped.startswith("["):
            parsed = json.loads(stripped)
            if not isinstance(parsed, list):
                raise ValueError("Lista em formato JSON inválida.")
            return [str(item).strip() for item in parsed if str(item).strip()]
        if stripped.startswith("{") and stripped.endswith("}"):
            inner = stripped[1:-1].strip()
            if not inner:
                return []
            return [
                item.strip().strip('"')
                for item in inner.split(",")
                if item.strip().strip('"')
            ]
        return [stripped]
    raise ValueError("Campo multivalorado deve ser uma lista de strings ou None.")


CpfStr = Annotated[str, BeforeValidator(normalize_cpf)]
MatriculaStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="Matrícula", max_length=7)),
]
NomeUsuarioStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="Nome do usuário", max_length=100)),
]
LoginStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="Login", max_length=45)),
]
CodDeptoStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="Código do departamento", max_length=5)),
]
CodDiscStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="Código da disciplina", max_length=8)),
]
StrListOrNone = Annotated[list[str] | None, BeforeValidator(_normalize_str_list)]


class UsuarioBase(BaseModel):
    """Atributos base da entidade universidade.usuario."""

    cpf: CpfStr
    nome: NomeUsuarioStr
    data_nascimento: date | None = None
    email: StrListOrNone = None
    telefone: StrListOrNone = None
    login: LoginStr | None = None
    senha: str | None = Field(default=None, max_length=32)


class UsuarioCreate(UsuarioBase):
    """Modelo de entrada para criação de Usuário."""


class UsuarioUpdate(BaseModel):
    """Modelo de entrada para atualização parcial de Usuário."""

    cpf: CpfStr | None = None
    nome: NomeUsuarioStr | None = None
    data_nascimento: date | None = None
    email: StrListOrNone = None
    telefone: StrListOrNone = None
    login: LoginStr | None = None
    senha: str | None = Field(default=None, max_length=32)


class Usuario(UsuarioBase):
    """Modelo completo retornado pelo banco para universidade.usuario."""

    model_config = ConfigDict(from_attributes=True)


class ProfessorBase(BaseModel):
    """Atributos base da entidade universidade.professor."""

    mat_professor: MatriculaStr
    cpf: CpfStr | None = None
    departamento: CodDeptoStr | None = None
    formacao: TipoFormacao | None = None
    data_admissao: date | None = None
    tipo_jornada_trabalho: TipoJornada | None = None
    salario: float | None = Field(default=None, ge=0)


class ProfessorCreate(ProfessorBase):
    """Modelo de entrada para criação de Professor."""


class ProfessorUpdate(BaseModel):
    """Modelo de entrada para atualização parcial de Professor."""

    mat_professor: MatriculaStr | None = None
    cpf: CpfStr | None = None
    departamento: CodDeptoStr | None = None
    formacao: TipoFormacao | None = None
    data_admissao: date | None = None
    tipo_jornada_trabalho: TipoJornada | None = None
    salario: float | None = Field(default=None, ge=0)


class Professor(ProfessorBase):
    """Modelo completo retornado pelo banco para universidade.professor."""

    model_config = ConfigDict(from_attributes=True)


class TurmaBase(BaseModel):
    """Atributos base da entidade universidade.turma."""

    cod_disc: CodDiscStr
    numero: int | None = Field(default=None, ge=1)
    ano: int | None = Field(default=None, ge=1900, le=32767)
    semestre: int | None = Field(default=None, ge=1, le=32767)


class TurmaCreate(TurmaBase):
    """Modelo de entrada para criação de Turma (id_turma opcional via sequence)."""

    id_turma: int | None = Field(default=None, ge=1)


class TurmaUpdate(BaseModel):
    """Modelo de entrada para atualização parcial de Turma."""

    cod_disc: CodDiscStr | None = None
    numero: int | None = Field(default=None, ge=1)
    ano: int | None = Field(default=None, ge=1900, le=32767)
    semestre: int | None = Field(default=None, ge=1, le=32767)


class Turma(TurmaBase):
    """Modelo completo retornado pelo banco para universidade.turma."""

    model_config = ConfigDict(from_attributes=True)

    id_turma: int = Field(..., ge=1)


class LecionaBase(BaseModel):
    """Atributos base da entidade associativa universidade.leciona."""

    id_turma: int = Field(..., ge=1)
    mat_professor: MatriculaStr


class LecionaCreate(LecionaBase):
    """Modelo de entrada para criação de vínculo Leciona."""


class LecionaUpdate(BaseModel):
    """Modelo de entrada para atualização de vínculo Leciona."""

    id_turma: int | None = Field(default=None, ge=1)
    mat_professor: MatriculaStr | None = None


class Leciona(LecionaBase):
    """Modelo completo retornado pelo banco para universidade.leciona."""

    model_config = ConfigDict(from_attributes=True)
