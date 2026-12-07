"""Modelos Pydantic e validações de domínio para as entidades NoSQL (Parte 2 - MongoDB)."""

from __future__ import annotations

from datetime import date
from functools import partial
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from src.domain.models_sql import CpfStr, StrListOrNone, _clean_non_empty_str

# Mesmos valores do enum universidade.status_estudante do Postgres (domínio idêntico nas duas fontes).
StatusVinculo = Literal["Ativo", "Cancelada", "Formando", "Graduado"]
TipoGrauNoSQL = Literal["Bacharelado", "Licenciatura Plena"]
TipoTurnoNoSQL = Literal["Matutino", "Vespertino", "Noturno", "Turno Indefinido"]
TipoNivelNoSQL = Literal["Graduação", "Mestrado", "Doutorado", "Lato"]

STATUS_VINCULO_VALUES: tuple[str, ...] = ("Ativo", "Cancelada", "Formando", "Graduado")
GRAU_VALUES: tuple[str, ...] = ("Bacharelado", "Licenciatura Plena")
TURNO_VALUES: tuple[str, ...] = ("Matutino", "Vespertino", "Noturno", "Turno Indefinido")
NIVEL_VALUES: tuple[str, ...] = ("Graduação", "Mestrado", "Doutorado", "Lato")

NomeNoSQLStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="Nome", max_length=100)),
]
LoginNoSQLStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="Login", max_length=45)),
]
MatriculaEstudanteStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="Matrícula do estudante", max_length=7)),
]
CodigoCursoStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="Código do curso", max_length=20)),
]
IdVinculoStr = Annotated[
    str,
    BeforeValidator(partial(_clean_non_empty_str, field_name="ID do vínculo", max_length=30)),
]


class UsuarioNoSQLBase(BaseModel):
    """Documento da coleção usuarios no MongoDB."""

    cpf: CpfStr
    nome: NomeNoSQLStr
    data_nascimento: date | None = None
    email: StrListOrNone = None
    telefone: StrListOrNone = None
    login: LoginNoSQLStr | None = None
    senha: str | None = Field(default=None, max_length=32)


class UsuarioNoSQLCreate(UsuarioNoSQLBase):
    """Entrada para criação de usuário no MongoDB."""


class UsuarioNoSQLUpdate(BaseModel):
    """Entrada para atualização parcial de usuário no MongoDB."""

    nome: NomeNoSQLStr | None = None
    data_nascimento: date | None = None
    email: StrListOrNone = None
    telefone: StrListOrNone = None
    login: LoginNoSQLStr | None = None
    senha: str | None = Field(default=None, max_length=32)


class UsuarioNoSQL(UsuarioNoSQLBase):
    """Representação completa de usuário armazenado no MongoDB."""

    model_config = ConfigDict(from_attributes=True)
    id: str | None = None


class CursoNoSQLBase(BaseModel):
    """Documento da coleção cursos no MongoDB."""

    codigo: CodigoCursoStr
    nome: NomeNoSQLStr
    grau: TipoGrauNoSQL | None = None
    turno: TipoTurnoNoSQL
    campus: str | None = Field(default=None, max_length=100)
    nivel: TipoNivelNoSQL | None = None


class CursoNoSQLCreate(CursoNoSQLBase):
    """Entrada para criação de curso no MongoDB."""


class CursoNoSQLUpdate(BaseModel):
    """Entrada para atualização parcial de curso no MongoDB."""

    nome: NomeNoSQLStr | None = None
    grau: TipoGrauNoSQL | None = None
    turno: TipoTurnoNoSQL | None = None
    campus: str | None = Field(default=None, max_length=100)
    nivel: TipoNivelNoSQL | None = None


class CursoNoSQL(CursoNoSQLBase):
    """Representação completa de curso armazenado no MongoDB."""

    model_config = ConfigDict(from_attributes=True)
    id: str | None = None


class EstudanteNoSQLBase(BaseModel):
    """Documento da coleção estudantes no MongoDB (referencia usuarios.cpf)."""

    matricula: MatriculaEstudanteStr
    usuario_cpf: CpfStr
    mc: float | None = Field(default=None, ge=0.0, le=10.0)
    ano_ingresso: int = Field(..., ge=1950, le=2100)


class EstudanteNoSQLCreate(EstudanteNoSQLBase):
    """Entrada para criação de estudante no MongoDB."""


class EstudanteNoSQLUpdate(BaseModel):
    """Entrada para atualização parcial de estudante no MongoDB."""

    usuario_cpf: CpfStr | None = None
    mc: float | None = Field(default=None, ge=0.0, le=10.0)
    ano_ingresso: int | None = Field(default=None, ge=1950, le=2100)


class EstudanteNoSQL(EstudanteNoSQLBase):
    """Representação completa de estudante armazenado no MongoDB."""

    model_config = ConfigDict(from_attributes=True)
    id: str | None = None


class VinculoNoSQLBase(BaseModel):
    """Documento da coleção vinculos no MongoDB (referencia estudantes e cursos)."""

    id_vinculo: IdVinculoStr
    estudante_matricula: MatriculaEstudanteStr
    curso_codigo: CodigoCursoStr
    data_entrada: date | None = None
    status: StatusVinculo = "Ativo"
    data_saida: date | None = None

    @model_validator(mode="after")
    def _validate_dates(self) -> VinculoNoSQLBase:
        if (
            self.data_entrada is not None
            and self.data_saida is not None
            and self.data_saida < self.data_entrada
        ):
            raise ValueError("Data de saída não pode ser anterior à data de entrada.")
        return self


class VinculoNoSQLCreate(VinculoNoSQLBase):
    """Entrada para criação de vínculo no MongoDB."""


class VinculoNoSQLUpdate(BaseModel):
    """Entrada para atualização parcial de vínculo no MongoDB."""

    estudante_matricula: MatriculaEstudanteStr | None = None
    curso_codigo: CodigoCursoStr | None = None
    data_entrada: date | None = None
    status: StatusVinculo | None = None
    data_saida: date | None = None

    @model_validator(mode="after")
    def _validate_dates(self) -> VinculoNoSQLUpdate:
        if (
            self.data_entrada is not None
            and self.data_saida is not None
            and self.data_saida < self.data_entrada
        ):
            raise ValueError("Data de saída não pode ser anterior à data de entrada.")
        return self


class VinculoNoSQL(VinculoNoSQLBase):
    """Representação completa de vínculo armazenado no MongoDB."""

    model_config = ConfigDict(from_attributes=True)
    id: str | None = None
