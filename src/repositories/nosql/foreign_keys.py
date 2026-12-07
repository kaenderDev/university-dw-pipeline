"""Registro das chaves estrangeiras das 16 coleções (o MongoDB não tem FOREIGN KEY nativa).

Cada entrada descreve uma FK do script ``universidade`` com os nomes de campo do MongoDB e a
regra de remoção (ON DELETE) que o serviço aplica. É a fonte única usada por
``src/services/nosql_integrity.py`` e citada em ``docs/MAPEAMENTO_NOSQL.md``.

Regras de remoção:
- ``RESTRICT``  : bloqueia a remoção se houver dependentes;
- ``CASCADE``   : remove os dependentes junto;
- ``SET NULL``  : remove o campo (NULL) dos dependentes.

ON UPDATE CASCADE do script não é necessário: as chaves de negócio são imutáveis nas coleções
(o serviço rejeita alteração de campo-chave), então nenhuma referência pode ficar para trás.
"""

from __future__ import annotations

from dataclasses import dataclass

RESTRICT = "RESTRICT"
CASCADE = "CASCADE"
SET_NULL = "SET NULL"


@dataclass(frozen=True)
class ForeignKey:
    """FK de ``collection.fields`` para ``ref_collection.ref_fields``."""

    name: str
    collection: str
    fields: tuple[str, ...]
    ref_collection: str
    ref_fields: tuple[str, ...]
    on_delete: str
    sql_on_delete: str  # regra declarada no script original (para documentar divergências)

    @property
    def label(self) -> str:
        left = ", ".join(self.fields)
        right = ", ".join(self.ref_fields)
        return f"FK {self.collection}({left}) -> {self.ref_collection}({right})"


def _fk(
    name: str,
    collection: str,
    fields: str | tuple[str, ...],
    ref_collection: str,
    ref_fields: str | tuple[str, ...],
    on_delete: str,
    sql_on_delete: str | None = None,
) -> ForeignKey:
    as_tuple = lambda value: (value,) if isinstance(value, str) else tuple(value)  # noqa: E731
    return ForeignKey(
        name=name,
        collection=collection,
        fields=as_tuple(fields),
        ref_collection=ref_collection,
        ref_fields=as_tuple(ref_fields),
        on_delete=on_delete,
        sql_on_delete=sql_on_delete or on_delete,
    )


FOREIGN_KEYS: tuple[ForeignKey, ...] = (
    # --- 4 coleções do CRUD (regras já existentes no NoSQLService: RESTRICT) -------------------
    _fk("fk_usuario (estudante)", "estudantes", "usuario_cpf", "usuarios", "cpf", RESTRICT, SET_NULL),
    _fk("fk_estudabte", "vinculos", "estudante_matricula", "estudantes", "matricula", RESTRICT, SET_NULL),
    _fk("fk_curso", "vinculos", "curso_codigo", "cursos", "codigo", RESTRICT, SET_NULL),
    # --- professor / departamento --------------------------------------------------------------
    _fk("fk_usuario (professor)", "professores", "cpf", "usuarios", "cpf", SET_NULL),
    _fk("fk_alocacao", "professores", "departamento", "departamentos", "cod_depto", SET_NULL),
    _fk("fk_chefia", "departamentos", "chefe", "professores", "mat_professor", SET_NULL),
    # --- plano / projeto -----------------------------------------------------------------------
    _fk("fk_projeto", "planos", "id_projeto", "projetos", "id_projeto", CASCADE),
    _fk("fk_professor (plano)", "planos", "mat_professor", "professores", "mat_professor", SET_NULL),
    # mat_estudante é parte da PK de plano: SET NULL é impossível (o Postgres recusa a remoção).
    _fk("fk_mat_estudante", "planos", "mat_estudante", "estudantes", "matricula", RESTRICT, SET_NULL),
    # --- disciplina ----------------------------------------------------------------------------
    _fk("fk_pre_req", "disciplinas", "pre_req", "disciplinas", "cod_disc", SET_NULL),
    _fk("fk_responsavel", "disciplinas", "depto_responsavel", "departamentos", "cod_depto", SET_NULL),
    # --- turma / leciona / cursa ---------------------------------------------------------------
    _fk("fk_disciplina", "turmas", "cod_disc", "disciplinas", "cod_disc", CASCADE),
    _fk("fk_semestre", "turmas", ("ano", "semestre"), "semestres", ("ano", "semestre"), RESTRICT, "NO ACTION"),
    _fk("fk_turma (leciona)", "leciona", "id_turma", "turmas", "id_turma", CASCADE),
    _fk("fk_professor (leciona)", "leciona", "mat_professor", "professores", "mat_professor", CASCADE),
    _fk("fk_turma (cursa)", "cursa", "id_turma", "turmas", "id_turma", CASCADE),
    _fk("fk_estudante (cursa)", "cursa", "mat_estudante", "estudantes", "matricula", CASCADE),
    # --- alocacao: o script não declara FKs; o grupo optou por exigi-las no MongoDB -------------
    _fk("fk_alocacao_turma", "alocacoes", "id_turma", "turmas", "id_turma", CASCADE, "(sem FK)"),
    _fk("fk_alocacao_horario", "alocacoes", "id_horario", "horarios", "id_horario", RESTRICT, "(sem FK)"),
    _fk("fk_alocacao_sala", "alocacoes", "id_sala", "salas", "id_sala", RESTRICT, "(sem FK)"),
)


def foreign_keys_of(collection: str) -> list[ForeignKey]:
    """FKs que partem de ``collection`` (referências que o documento faz a outros)."""
    return [fk for fk in FOREIGN_KEYS if fk.collection == collection]


def foreign_keys_to(collection: str) -> list[ForeignKey]:
    """FKs que chegam em ``collection`` (quem depende dos documentos dela)."""
    return [fk for fk in FOREIGN_KEYS if fk.ref_collection == collection]
