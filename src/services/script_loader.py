"""Carga das linhas do script original ``universidade`` nas 16 coleções do MongoDB.

Cada linha passa pelas mesmas 3 camadas de restrição do CRUD (Pydantic, integridade referencial
no serviço e ``$jsonSchema``/índices únicos no MongoDB). Se o script violasse alguma restrição, a
carga pararia com o erro, em vez de gravar dado inconsistente.

A carga é idempotente: o que já existe (pela chave de negócio) é contado como "já existia" e
não é regravado, então pode ser repetida e convive com linhas inseridas pelo CRUD.

Correspondência com o relacional (detalhes em ``docs/MAPEAMENTO_NOSQL.md``):
- ``curso.idCurso`` (SERIAL)    -> ``cursos.codigo`` = texto do número (``"1"``, ``"2"``...);
- ``vinculo.idVinculo`` (SERIAL) -> ``vinculos.id_vinculo`` = texto do número;
- ``vinculo.curso`` (FK inteira)  -> ``vinculos.curso_codigo`` = texto do número;
- ``estudante.mat_estudante``     -> ``estudantes.matricula``; ``estudante.cpf`` -> ``usuario_cpf``;
- as demais colunas mantêm o nome da tabela de origem.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from src.domain.models_nosql import (
    CursoNoSQLCreate,
    EstudanteNoSQLCreate,
    UsuarioNoSQLCreate,
    VinculoNoSQLCreate,
)
from src.infrastructure.mongo_connection import MongoConnection
from src.services.nosql_catalog_service import CatalogService
from src.services.nosql_errors import NoSQLServiceError
from src.services.nosql_service import NoSQLService
from src.services.sql_script_parser import ParsedScript, parse_script_file

DEFAULT_SCRIPT = Path(__file__).resolve().parents[2] / "schemas" / "universidade.sql"

# tabela do script -> coleção do MongoDB, na ordem em que as FKs permitem inserir.
LOAD_ORDER: list[tuple[str, str]] = [
    ("usuario", "usuarios"),
    ("departamento", "departamentos"),
    ("professor", "professores"),
    ("estudante", "estudantes"),
    ("curso", "cursos"),
    ("vinculo", "vinculos"),
    ("projeto", "projetos"),
    ("plano", "planos"),
    ("disciplina", "disciplinas"),
    ("semestre", "semestres"),
    ("sala", "salas"),
    ("horario", "horarios"),
    ("turma", "turmas"),
    ("leciona", "leciona"),
    ("cursa", "cursa"),
    ("alocacao", "alocacoes"),
]

class ScriptLoadError(Exception):
    """Falha ao carregar uma linha do script (indica tabela e linha)."""

    def __init__(self, table: str, row: dict[str, Any], cause: Exception) -> None:
        super().__init__(f"Falha ao carregar '{table}' {row}: {cause}")
        self.table = table
        self.row = row
        self.cause = cause


@dataclass
class LoadReport:
    """Resumo da carga por coleção."""

    inseridos: dict[str, int] = field(default_factory=dict)
    ja_existiam: dict[str, int] = field(default_factory=dict)
    atualizacoes: int = 0
    # linhas que já existiam no banco com conteúdo diferente do script (ex.: dados de exemplo antigos)
    divergentes: list[str] = field(default_factory=list)

    @property
    def total_inseridos(self) -> int:
        return sum(self.inseridos.values())

    @property
    def total_ja_existiam(self) -> int:
        return sum(self.ja_existiam.values())


def _clean(row: dict[str, Any]) -> dict[str, Any]:
    return {name: value for name, value in row.items() if value is not None}


class ScriptLoader:
    """Interpreta o script SQL e grava as linhas nas coleções pelos serviços da Parte 2."""

    def __init__(
        self,
        connection: MongoConnection,
        *,
        nosql_service: NoSQLService | None = None,
        catalog_service: CatalogService | None = None,
    ) -> None:
        self.connection = connection
        self.nosql = nosql_service or NoSQLService(connection)
        self.catalog = catalog_service or CatalogService(connection)

    # ------------------------------------------------------------------ preparação de cada linha
    #
    # Cada ``_xxx`` devolve (filtro da chave, documento esperado, função que grava). Com isso o
    # carregador sabe se a linha já existe e se o que existe é igual ao que o script manda.

    @staticmethod
    def _doc(model: Any) -> dict[str, Any]:
        return {name: value for name, value in model.model_dump(mode="json").items() if value is not None}

    def _usuario(self, row: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], Callable[[], Any]]:
        data = UsuarioNoSQLCreate(**_clean(row))
        return {"cpf": data.cpf}, self._doc(data), lambda: self.nosql.create_usuario(data)

    def _estudante(self, row: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], Callable[[], Any]]:
        data = EstudanteNoSQLCreate(
            matricula=row["mat_estudante"],
            usuario_cpf=row["cpf"],
            mc=row["mc"],
            ano_ingresso=row["ano_ingresso"],
        )
        return {"matricula": data.matricula}, self._doc(data), lambda: self.nosql.create_estudante(data)

    def _curso(self, row: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], Callable[[], Any]]:
        data = CursoNoSQLCreate(
            codigo=str(row["idcurso"]),
            nome=row["nome"],
            grau=row["grau"],
            turno=row["turno"],
            campus=row["campus"],
            nivel=row["nivel"],
        )
        return {"codigo": data.codigo}, self._doc(data), lambda: self.nosql.create_curso(data)

    def _vinculo(self, row: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], Callable[[], Any]]:
        data = VinculoNoSQLCreate(
            id_vinculo=str(row["idvinculo"]),
            estudante_matricula=row["mat_estudante"],
            curso_codigo=str(row["curso"]),
            data_entrada=row["data_entrada"],
            status=row["status"],
            data_saida=row["data_saida"],
        )
        return {"id_vinculo": data.id_vinculo}, self._doc(data), lambda: self.nosql.create_vinculo(data)

    def _catalog_insert(
        self, collection: str, row: dict[str, Any], final_row: dict[str, Any] | None = None
    ) -> tuple[dict[str, Any], dict[str, Any], Callable[[], Any]]:
        payload = _clean(row)
        key = self.catalog.key_of(collection, payload)
        # final_row = a linha depois dos UPDATEs do script (é com ela que o banco deve ficar igual)
        expected = self.catalog.expected_document(collection, _clean(final_row or row))
        return key, expected, lambda: self.catalog.insert(collection, payload)

    def _prepare(
        self,
        table: str,
        collection: str,
        row: dict[str, Any],
        final_row: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any], Callable[[], Any]]:
        core: dict[str, Callable[[dict[str, Any]], tuple[dict[str, Any], dict[str, Any], Callable[[], Any]]]] = {
            "usuario": self._usuario,
            "estudante": self._estudante,
            "curso": self._curso,
            "vinculo": self._vinculo,
        }
        if table in core:
            return core[table](row)
        return self._catalog_insert(collection, row, final_row)

    # ------------------------------------------------------------------ execução

    def load(self, parsed: ParsedScript) -> LoadReport:
        """Grava as linhas já interpretadas respeitando a ordem das FKs."""
        report = LoadReport()
        for table, collection in LOAD_ORDER:
            rows = parsed.rows.get(table, [])
            report.inseridos[collection] = 0
            report.ja_existiam[collection] = 0
            for row in rows:
                try:
                    final_row = self._apply_script_updates(parsed, table, row)
                    key, expected, write = self._prepare(table, collection, row, final_row)
                    stored = self.connection.get_collection(collection).find_one(key)
                    if stored is not None:
                        report.ja_existiam[collection] += 1
                        stored.pop("_id", None)
                        if stored != expected:
                            report.divergentes.append(f"{collection} {key}")
                        continue
                    write()
                    report.inseridos[collection] += 1
                except (NoSQLServiceError, ValueError) as exc:
                    raise ScriptLoadError(table, row, exc) from exc

            # No script, o UPDATE de departamento.chefe vem depois dos professores existirem.
            if table == "professor":
                report.atualizacoes += self._apply_updates(parsed, report)
        return report

    @staticmethod
    def _apply_script_updates(parsed: ParsedScript, table: str, row: dict[str, Any]) -> dict[str, Any]:
        """Aplica à linha os UPDATEs do script que a atingem (só para comparar com o banco)."""
        final = dict(row)
        for update in parsed.updates:
            if update["table"] == table and all(final.get(k) == v for k, v in update["where"].items()):
                final.update(update["set"])
        return final

    def _apply_updates(self, parsed: ParsedScript, report: LoadReport) -> int:
        applied = 0
        for update in parsed.updates:
            if update["table"] != "departamento":
                continue
            where = update["where"]
            current = self.catalog.get("departamentos", where)
            if current is None:
                raise ScriptLoadError("departamento", where, NoSQLServiceError("departamento inexistente"))
            if all(current.get(name) == value for name, value in update["set"].items()):
                continue
            try:
                self.catalog.update("departamentos", where, update["set"])
            except NoSQLServiceError as exc:
                raise ScriptLoadError("departamento", where, exc) from exc
            applied += 1
        return applied

    def load_file(self, path: str | Path | None = None) -> LoadReport:
        """Lê o script SQL (por padrão ``schemas/universidade.sql``) e grava nas coleções."""
        return self.load(parse_script_file(path or DEFAULT_SCRIPT))
