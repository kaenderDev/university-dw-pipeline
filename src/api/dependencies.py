"""Gerenciamento de ciclo de vida das conexões e status em tempo real dos bancos."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import inspect, text

from src.infrastructure import Config, MongoConnection, PostgresConnection
from src.services.dw_analytics_service import DWAnalyticsService
from src.services.nosql_service import NoSQLService
from src.services.sql_service import SQLService

_SQLITE_OPERACIONAL_DDL = (
    """
    CREATE TABLE IF NOT EXISTS departamento (
        cod_depto TEXT PRIMARY KEY,
        nome TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS disciplina (
        cod_disc TEXT PRIMARY KEY,
        nome TEXT NOT NULL,
        creditos INTEGER,
        depto_responsavel TEXT REFERENCES departamento(cod_depto) ON DELETE SET NULL ON UPDATE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS semestre (
        ano INTEGER NOT NULL,
        semestre INTEGER NOT NULL,
        PRIMARY KEY (ano, semestre)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS usuario (
        cpf NUMERIC(13) PRIMARY KEY,
        nome TEXT NOT NULL,
        data_nascimento TEXT,
        email TEXT,
        telefone TEXT,
        login TEXT UNIQUE,
        senha TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS professor (
        mat_professor TEXT PRIMARY KEY,
        cpf NUMERIC(13) UNIQUE REFERENCES usuario(cpf) ON DELETE SET NULL ON UPDATE CASCADE,
        departamento TEXT REFERENCES departamento(cod_depto) ON DELETE SET NULL ON UPDATE CASCADE,
        formacao TEXT,
        data_admissao TEXT,
        tipo_jornada_trabalho TEXT,
        salario REAL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS turma (
        id_turma INTEGER PRIMARY KEY AUTOINCREMENT,
        cod_disc TEXT NOT NULL REFERENCES disciplina(cod_disc) ON DELETE CASCADE ON UPDATE CASCADE,
        numero INTEGER,
        ano INTEGER,
        semestre INTEGER,
        UNIQUE (cod_disc, numero, semestre, ano),
        FOREIGN KEY (ano, semestre) REFERENCES semestre(ano, semestre) ON UPDATE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS leciona (
        id_turma INTEGER NOT NULL REFERENCES turma(id_turma) ON DELETE CASCADE ON UPDATE CASCADE,
        mat_professor TEXT NOT NULL REFERENCES professor(mat_professor) ON DELETE CASCADE ON UPDATE CASCADE,
        PRIMARY KEY (id_turma, mat_professor)
    )
    """,
)


def bootstrap_sqlite_operacional_if_needed(pg: PostgresConnection) -> None:
    """Inicializa tabelas e referências básicas apenas quando em fallback SQLite vazio."""
    if not pg.is_local_fallback:
        return
    engine = pg.get_engine()
    if engine.dialect.name != "sqlite":
        return

    existing_tables = set(inspect(engine).get_table_names())
    with pg.get_session() as session:
        for ddl in _SQLITE_OPERACIONAL_DDL:
            session.execute(text(ddl))

        if "departamento" not in existing_tables:
            session.execute(
                text(
                    "INSERT OR IGNORE INTO departamento (cod_depto, nome) VALUES "
                    "('DCOMP', 'Departamento de Computação'), "
                    "('DMA', 'Departamento de Matemática'), "
                    "('DFI', 'Departamento de Física'), "
                    "('DECAT', 'Departamento de Estatística e Ciências Atuariais')"
                )
            )
            session.execute(
                text(
                    "INSERT OR IGNORE INTO disciplina (cod_disc, nome, creditos, depto_responsavel) VALUES "
                    "('COMP0311', 'Banco de Dados', 4, 'DCOMP'), "
                    "('COMP0409', 'Engenharia de Dados', 4, 'DCOMP'), "
                    "('MAT0064', 'Cálculo I', 4, 'DMA')"
                )
            )
            session.execute(
                text(
                    "INSERT OR IGNORE INTO semestre (ano, semestre) VALUES "
                    "(2024, 1), (2024, 2), (2025, 1), (2025, 2), (2026, 1), (2026, 2)"
                )
            )


@dataclass
class AppRuntime:
    """Mantém conexões ativas com PostgreSQL Operacional, MongoDB e PostgreSQL DW."""

    config: Config | None = None
    pg_operacional: PostgresConnection = field(init=False)
    mongo_conn: MongoConnection = field(init=False)
    pg_dw: PostgresConnection = field(init=False)
    sql_service: SQLService = field(init=False)
    nosql_service: NoSQLService = field(init=False)
    dw_service: DWAnalyticsService = field(init=False)
    _reload_env_on_reconnect: bool = field(init=False, default=True)

    def __post_init__(self) -> None:
        if self.config is None:
            self.config = Config.from_env(override=False)
            self._reload_env_on_reconnect = True
        else:
            self._reload_env_on_reconnect = False

        self.pg_operacional = PostgresConnection.for_operacional(self.config)
        bootstrap_sqlite_operacional_if_needed(self.pg_operacional)
        self.mongo_conn = MongoConnection(self.config)
        self.pg_dw = PostgresConnection.for_dw(self.config)
        self.sql_service = SQLService(self.pg_operacional)
        self.nosql_service = NoSQLService(self.mongo_conn)
        self.dw_service = DWAnalyticsService(self.pg_dw)

    def reconnect_all(self) -> dict[str, Any]:
        """Reestabelece as 3 conexões (útil caso RDS/Mongo fiquem disponíveis após o start)."""
        if self._reload_env_on_reconnect:
            self.config = Config.from_env(override=True)
        assert self.config is not None

        self.pg_operacional.config = self.config
        self.pg_operacional.connect()
        bootstrap_sqlite_operacional_if_needed(self.pg_operacional)

        self.mongo_conn.config = self.config
        self.mongo_conn.connect()

        self.pg_dw.config = self.config
        self.pg_dw.connect()

        self.sql_service = SQLService(self.pg_operacional)
        self.nosql_service = NoSQLService(self.mongo_conn)
        self.dw_service = DWAnalyticsService(self.pg_dw)

        return self.health_snapshot()

    def _check_postgres(
        self,
        conn: PostgresConnection,
        key: str,
        label: str,
        role: str,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        connected = conn.test_connection()
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        mode = "Fallback Local (SQLite)" if conn.is_local_fallback else "PostgreSQL AWS RDS"
        return {
            "key": key,
            "label": label,
            "role": role,
            "engine": "sqlite" if conn.is_local_fallback else "postgresql",
            "database": conn.database,
            "connected": connected,
            "is_local_fallback": conn.is_local_fallback,
            "mode": mode,
            "latency_ms": latency_ms,
            "fallback_reason": conn.fallback_reason,
        }

    def _check_mongo(self) -> dict[str, Any]:
        started = time.perf_counter()
        connected = self.mongo_conn.ping()
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        mode = (
            "Fallback Local (Memória)"
            if self.mongo_conn.is_local_fallback
            else "MongoDB Remoto"
        )
        return {
            "key": "mongodb",
            "label": "MongoDB NoSQL",
            "role": "Parte 2 · Documentos",
            "engine": "in-memory" if self.mongo_conn.is_local_fallback else "mongodb",
            "database": self.mongo_conn.database_name,
            "connected": connected,
            "is_local_fallback": self.mongo_conn.is_local_fallback,
            "mode": mode,
            "latency_ms": latency_ms,
            "fallback_reason": self.mongo_conn.fallback_reason,
        }

    def health_snapshot(self) -> dict[str, Any]:
        """Executa verificação em tempo real dos 3 bancos do sistema."""
        databases = [
            self._check_postgres(
                self.pg_operacional,
                "postgres_operacional",
                "PostgreSQL Operacional",
                "Parte 1 · Relacional",
            ),
            self._check_mongo(),
            self._check_postgres(
                self.pg_dw,
                "postgres_dw",
                "PostgreSQL DW",
                "Parte 3 · Esquema Estrela",
            ),
        ]
        all_connected = all(db["connected"] for db in databases)
        any_fallback = any(db["is_local_fallback"] for db in databases)
        return {
            "status": "ok" if all_connected else "degraded",
            "any_fallback": any_fallback,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "databases": databases,
        }

    def close(self) -> None:
        """Fecha todas as conexões gerenciadas pelo runtime."""
        self.pg_operacional.close()
        self.mongo_conn.close()
        self.pg_dw.close()
