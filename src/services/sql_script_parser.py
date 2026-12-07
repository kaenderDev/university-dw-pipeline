"""Leitura dos comandos INSERT/UPDATE do script ``universidade`` (sem precisar de um Postgres).

Só interpreta o que o script de carga usa: ``INSERT INTO universidade.<tabela> VALUES (...)``
(em uma ou várias linhas, com ou sem lista de colunas) e ``UPDATE universidade.<tabela> SET
col = valor WHERE col = valor``. Os literais são convertidos para tipos Python:

* ``NULL``                      -> ``None``
* números                       -> ``int`` ou ``float``
* ``'texto'``                   -> ``str`` (aspas simples duplicadas viram uma)
* ``'1980/03/05'`` ou ``'1972/08/3'`` -> ``date`` (quando a coluna é de data)
* ``'{"a","b"}'`` ou ``'{a}'``    -> ``list[str]`` (quando a coluna é array)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

# Ordem das colunas de cada tabela no CREATE TABLE do script e o tipo de conversão necessário.
TABLE_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "usuario": [
        ("cpf", "text"),
        ("nome", "text"),
        ("data_nascimento", "date"),
        ("email", "array"),
        ("telefone", "array"),
        ("login", "text"),
        ("senha", "text"),
    ],
    "professor": [
        ("mat_professor", "text"),
        ("cpf", "text"),
        ("departamento", "text"),
        ("formacao", "text"),
        ("data_admissao", "date"),
        ("tipo_jornada_trabalho", "text"),
        ("salario", "number"),
    ],
    "departamento": [
        ("cod_depto", "text"),
        ("nome", "text"),
        ("chefe", "text"),
        ("orcamento", "number"),
        ("comissal", "number"),
    ],
    "curso": [
        ("idcurso", "number"),
        ("nome", "text"),
        ("grau", "text"),
        ("turno", "text"),
        ("campus", "text"),
        ("nivel", "text"),
    ],
    "estudante": [
        ("mat_estudante", "text"),
        ("cpf", "text"),
        ("mc", "number"),
        ("ano_ingresso", "number"),
    ],
    "vinculo": [
        ("idvinculo", "number"),
        ("mat_estudante", "text"),
        ("curso", "number"),
        ("data_entrada", "date"),
        ("status", "text"),
        ("data_saida", "date"),
    ],
    "projeto": [("id_projeto", "number"), ("descricao", "text")],
    "plano": [
        ("id_projeto", "number"),
        ("mat_professor", "text"),
        ("mat_estudante", "text"),
        ("ano", "number"),
    ],
    "disciplina": [
        ("cod_disc", "text"),
        ("nome", "text"),
        ("pre_req", "text"),
        ("creditos", "number"),
        ("depto_responsavel", "text"),
    ],
    "semestre": [
        ("ano", "number"),
        ("semestre", "number"),
        ("data_inicio", "date"),
        ("data_fom", "date"),
    ],
    "sala": [("id_sala", "number"), ("descricao", "text")],
    "horario": [("id_horario", "number"), ("dia", "text"), ("slot", "number")],
    "turma": [
        ("id_turma", "number"),
        ("cod_disc", "text"),
        ("numero", "number"),
        ("ano", "number"),
        ("semestre", "number"),
    ],
    "leciona": [("id_turma", "number"), ("mat_professor", "text")],
    "alocacao": [("id_turma", "number"), ("id_horario", "number"), ("id_sala", "number")],
    "cursa": [("mat_estudante", "text"), ("id_turma", "number"), ("nota", "number")],
}


class ScriptParseError(ValueError):
    """Comando do script que o parser não sabe interpretar."""


@dataclass
class ParsedScript:
    """Linhas (como dicionários coluna -> valor) e UPDATEs lidos do script."""

    rows: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    updates: list[dict[str, Any]] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        return {table: len(rows) for table, rows in self.rows.items()}


def _split_statements(sql: str) -> list[str]:
    """Separa por ';' ignorando ';' dentro de aspas simples e removendo comentários '--'."""
    statements: list[str] = []
    buffer: list[str] = []
    in_quote = False
    i = 0
    while i < len(sql):
        char = sql[i]
        if in_quote:
            buffer.append(char)
            if char == "'":
                if i + 1 < len(sql) and sql[i + 1] == "'":
                    buffer.append("'")
                    i += 1
                else:
                    in_quote = False
        elif char == "'":
            in_quote = True
            buffer.append(char)
        elif char == "-" and sql.startswith("--", i):
            newline = sql.find("\n", i)
            i = len(sql) if newline == -1 else newline
            continue
        elif char == ";":
            statements.append("".join(buffer).strip())
            buffer = []
        else:
            buffer.append(char)
        i += 1
    tail = "".join(buffer).strip()
    if tail:
        statements.append(tail)
    return [stmt for stmt in statements if stmt]


def _split_values(text: str) -> list[str]:
    """Divide a lista de valores por vírgulas fora de aspas, chaves e parênteses."""
    parts: list[str] = []
    buffer: list[str] = []
    in_quote = False
    depth = 0
    i = 0
    while i < len(text):
        char = text[i]
        if in_quote:
            buffer.append(char)
            if char == "'":
                if i + 1 < len(text) and text[i + 1] == "'":
                    buffer.append("'")
                    i += 1
                else:
                    in_quote = False
        elif char == "'":
            in_quote = True
            buffer.append(char)
        elif char in "({[":
            depth += 1
            buffer.append(char)
        elif char in ")}]":
            depth -= 1
            buffer.append(char)
        elif char == "," and depth == 0:
            parts.append("".join(buffer).strip())
            buffer = []
        else:
            buffer.append(char)
        i += 1
    parts.append("".join(buffer).strip())
    return parts


def _unquote(token: str) -> str:
    return token[1:-1].replace("''", "'")


def _parse_date(text: str) -> date:
    pieces = re.split(r"[/-]", text.strip())
    if len(pieces) != 3:
        raise ScriptParseError(f"Data inválida: {text!r}")
    year, month, day = (int(piece) for piece in pieces)
    return date(year, month, day)


def _parse_array(text: str) -> list[str]:
    inner = text.strip()
    if not (inner.startswith("{") and inner.endswith("}")):
        raise ScriptParseError(f"Array inválido: {text!r}")
    inner = inner[1:-1].strip()
    if not inner:
        return []
    items = _split_values(inner)
    return [_unquote(item) if item.startswith("'") else item.strip().strip('"') for item in items]


def _convert(token: str, kind: str) -> Any:
    token = token.strip()
    if token.upper() == "NULL":
        return None
    if kind == "number":
        number = float(token)
        return int(number) if re.fullmatch(r"-?\d+", token) else number
    if not token.startswith("'"):
        raise ScriptParseError(f"Literal de texto esperado, recebido: {token!r}")
    text = _unquote(token)
    if kind == "date":
        return _parse_date(text)
    if kind == "array":
        return _parse_array(text)
    return text


_INSERT_RE = re.compile(
    r"^INSERT\s+INTO\s+universidade\.(?P<table>\w+)\s*(?:\((?P<cols>[^)]*)\))?\s*VALUES\s*\((?P<values>.*)\)\s*$",
    re.IGNORECASE | re.DOTALL,
)
_UPDATE_RE = re.compile(
    r"^UPDATE\s+universidade\.(?P<table>\w+)\s+SET\s+(?P<set_col>\w+)\s*=\s*(?P<set_val>'(?:[^']|'')*'|NULL|-?\d+(?:\.\d+)?)"
    r"\s+WHERE\s+(?P<where_col>\w+)\s*=\s*(?P<where_val>'(?:[^']|'')*'|-?\d+(?:\.\d+)?)\s*$",
    re.IGNORECASE | re.DOTALL,
)


def _literal(token: str) -> Any:
    token = token.strip()
    if token.upper() == "NULL":
        return None
    if token.startswith("'"):
        return _unquote(token)
    return int(token) if re.fullmatch(r"-?\d+", token) else float(token)


def parse_script_text(sql: str) -> ParsedScript:
    """Interpreta o texto do script e devolve as linhas inseridas e os UPDATEs."""
    parsed = ParsedScript()
    for statement in _split_statements(sql):
        head = statement.lstrip().upper()
        if head.startswith("INSERT"):
            match = _INSERT_RE.match(statement)
            if match is None:
                raise ScriptParseError(f"INSERT não reconhecido: {statement[:80]!r}")
            table = match.group("table").lower()
            if table not in TABLE_COLUMNS:
                raise ScriptParseError(f"Tabela desconhecida no script: {table!r}")
            spec = TABLE_COLUMNS[table]
            tokens = _split_values(match.group("values"))
            if match.group("cols"):
                names = [name.strip().lower() for name in match.group("cols").split(",")]
                kinds = dict(spec)
                spec = [(name, kinds[name]) for name in names]
            if len(tokens) != len(spec):
                raise ScriptParseError(
                    f"{table}: esperados {len(spec)} valores, recebidos {len(tokens)} em {statement[:80]!r}"
                )
            row = {name: _convert(token, kind) for (name, kind), token in zip(spec, tokens, strict=True)}
            parsed.rows.setdefault(table, []).append(row)
        elif head.startswith("UPDATE"):
            match = _UPDATE_RE.match(statement)
            if match is None:
                raise ScriptParseError(f"UPDATE não reconhecido: {statement[:80]!r}")
            parsed.updates.append(
                {
                    "table": match.group("table").lower(),
                    "set": {match.group("set_col").lower(): _literal(match.group("set_val"))},
                    "where": {match.group("where_col").lower(): _literal(match.group("where_val"))},
                }
            )
    return parsed


def parse_script_file(path: str | Path) -> ParsedScript:
    """Lê o arquivo SQL (UTF-8) e interpreta seus INSERT/UPDATE."""
    return parse_script_text(Path(path).read_text(encoding="utf-8"))
