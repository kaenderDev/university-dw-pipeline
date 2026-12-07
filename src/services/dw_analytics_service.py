"""Camada de serviço analítico para o Data Warehouse (Parte 3 — Esquema Estrela)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from src.infrastructure.postgres_connection import PostgresConnection

DW_TABLES = (
    "dim_departamento",
    "dim_disciplina",
    "dim_professor",
    "dim_semestre",
    "fato_turma",
)


class DWAnalyticsService:
    """Consulta o PostgreSQL DW (fato_turma + dimensões) populado pelo Apache Hop."""

    def __init__(self, connection: PostgresConnection) -> None:
        self.connection = connection

    def _detect_schema_prefix(self) -> tuple[bool, str | None, list[str]]:
        """Detecta automaticamente o schema onde as tabelas do DW residem."""
        engine = self.connection.get_engine()
        inspector = inspect(engine)

        if engine.dialect.name == "sqlite":
            existing = set(inspector.get_table_names())
            missing = [tbl for tbl in DW_TABLES if tbl not in existing]
            return len(missing) == 0, "", missing

        schemas_to_check = ["public", "dw", None]
        for schema in schemas_to_check:
            existing = set(inspector.get_table_names(schema=schema))
            if "fato_turma" in existing:
                missing = [tbl for tbl in DW_TABLES if tbl not in existing]
                prefix = f"{schema}." if schema else ""
                return len(missing) == 0, prefix, missing

        return False, None, list(DW_TABLES)

    def _build_where(
        self,
        *,
        departamento: str | None,
        disciplina: str | None,
        ano_inicio: int,
        ano_fim: int,
        fonte_origem: str | None,
    ) -> tuple[str, dict[str, Any]]:
        clauses = ["ds.ano BETWEEN :ano_inicio AND :ano_fim"]
        params: dict[str, Any] = {"ano_inicio": ano_inicio, "ano_fim": ano_fim}

        if departamento:
            clauses.append("dep.codigo_sigla = :departamento")
            params["departamento"] = departamento.strip()
        if disciplina:
            clauses.append("disc.codigo = :disciplina")
            params["disciplina"] = disciplina.strip()
        if fonte_origem:
            clauses.append("ft.fonte_origem = :fonte_origem")
            params["fonte_origem"] = fonte_origem.strip()

        return " AND ".join(clauses), params

    def get_filter_options(self) -> dict[str, Any]:
        """Retorna valores disponíveis nas dimensões para os filtros do dashboard."""
        ready, prefix, missing = self._detect_schema_prefix()
        if not ready or prefix is None:
            return {
                "tables_ready": False,
                "missing_tables": missing,
                "departamentos": [],
                "disciplinas": [],
                "anos": list(range(2020, 2027)),
                "fontes_origem": [],
            }

        with self.connection.get_session() as session:
            deptos = [
                dict(row)
                for row in session.execute(
                    text(
                        f"SELECT codigo_sigla, nome FROM {prefix}dim_departamento "
                        "ORDER BY codigo_sigla"
                    )
                ).mappings()
            ]
            disciplinas = [
                dict(row)
                for row in session.execute(
                    text(
                        f"SELECT codigo, nome, departamento_responsavel "
                        f"FROM {prefix}dim_disciplina ORDER BY codigo"
                    )
                ).mappings()
            ]
            anos = [
                int(row[0])
                for row in session.execute(
                    text(
                        f"SELECT DISTINCT ano FROM {prefix}dim_semestre ORDER BY ano"
                    )
                ).all()
                if row[0] is not None
            ]
            fontes = [
                str(row[0])
                for row in session.execute(
                    text(
                        f"SELECT DISTINCT fonte_origem FROM {prefix}fato_turma "
                        "WHERE fonte_origem IS NOT NULL ORDER BY fonte_origem"
                    )
                ).all()
            ]

        return {
            "tables_ready": True,
            "missing_tables": [],
            "departamentos": deptos,
            "disciplinas": disciplinas,
            "anos": anos or list(range(2020, 2027)),
            "fontes_origem": fontes,
        }

    def get_overview(
        self,
        *,
        departamento: str | None = None,
        disciplina: str | None = None,
        ano_inicio: int = 2020,
        ano_fim: int = 2026,
        fonte_origem: str | None = None,
    ) -> dict[str, Any]:
        """Calcula KPIs, série semestral (2020–2026) e quebras por departamento/disciplina."""
        ready, prefix, missing = self._detect_schema_prefix()
        empty_summary = {
            "total_turmas": 0,
            "total_matriculados": 0,
            "total_aprovados": 0,
            "total_reprovados": 0,
            "taxa_aprovacao": 0.0,
            "taxa_reprovacao": 0.0,
            "media_geral": None,
        }

        if not ready or prefix is None:
            return {
                "dw_status": {
                    "tables_ready": False,
                    "has_data": False,
                    "total_rows_dw": 0,
                    "missing_tables": missing,
                    "is_local_fallback": self.connection.is_local_fallback,
                    "database": self.connection.database,
                    "message": (
                        "Tabelas do Esquema Estrela (fato_turma e dimensões) não encontradas "
                        "neste banco. Execute o workflow do Apache Hop (wf_carga_dw.hwf) "
                        "contra o PostgreSQL DW."
                    ),
                },
                "summary": empty_summary,
                "by_semester": [],
                "by_department": [],
                "by_discipline": [],
            }

        where_sql, params = self._build_where(
            departamento=departamento,
            disciplina=disciplina,
            ano_inicio=ano_inicio,
            ano_fim=ano_fim,
            fonte_origem=fonte_origem,
        )
        joins_sql = (
            f"FROM {prefix}fato_turma ft "
            f"JOIN {prefix}dim_semestre ds ON ds.sk_semestre = ft.sk_semestre "
            f"JOIN {prefix}dim_departamento dep ON dep.sk_departamento = ft.sk_departamento "
            f"JOIN {prefix}dim_disciplina disc ON disc.sk_disciplina = ft.sk_disciplina "
            f"JOIN {prefix}dim_professor prof ON prof.sk_professor = ft.sk_professor "
        )

        try:
            with self.connection.get_session() as session:
                total_rows_dw = int(
                    session.execute(
                        text(f"SELECT COUNT(*) FROM {prefix}fato_turma")
                    ).scalar_one()
                )

                summary_row = session.execute(
                    text(
                        "SELECT "
                        "COUNT(*) AS total_turmas, "
                        "COALESCE(SUM(ft.num_discentes_matriculados), 0) AS total_matriculados, "
                        "COALESCE(SUM(ft.num_aprovados), 0) AS total_aprovados, "
                        "COALESCE(SUM(ft.num_reprovados), 0) AS total_reprovados, "
                        "SUM(CASE WHEN ft.media_notas IS NOT NULL "
                        "    THEN ft.media_notas * (CASE WHEN COALESCE(ft.num_discentes_matriculados, 0) > 0 "
                        "        THEN ft.num_discentes_matriculados ELSE 1 END) ELSE 0 END) AS soma_ponderada, "
                        "SUM(CASE WHEN ft.media_notas IS NOT NULL "
                        "    THEN (CASE WHEN COALESCE(ft.num_discentes_matriculados, 0) > 0 "
                        "        THEN ft.num_discentes_matriculados ELSE 1 END) ELSE 0 END) AS peso_total "
                        f"{joins_sql} WHERE {where_sql}"
                    ),
                    params,
                ).mappings().one()

                semester_rows = session.execute(
                    text(
                        "SELECT "
                        "ds.ano, "
                        "ds.periodo, "
                        "COALESCE(ds.rotulo_semestre, CAST(ds.ano AS TEXT) || '.' || CAST(ds.periodo AS TEXT)) AS rotulo_semestre, "
                        "COUNT(*) AS total_turmas, "
                        "COALESCE(SUM(ft.num_discentes_matriculados), 0) AS total_matriculados, "
                        "COALESCE(SUM(ft.num_aprovados), 0) AS total_aprovados, "
                        "COALESCE(SUM(ft.num_reprovados), 0) AS total_reprovados, "
                        "SUM(CASE WHEN ft.media_notas IS NOT NULL "
                        "    THEN ft.media_notas * (CASE WHEN COALESCE(ft.num_discentes_matriculados, 0) > 0 "
                        "        THEN ft.num_discentes_matriculados ELSE 1 END) ELSE 0 END) AS soma_ponderada, "
                        "SUM(CASE WHEN ft.media_notas IS NOT NULL "
                        "    THEN (CASE WHEN COALESCE(ft.num_discentes_matriculados, 0) > 0 "
                        "        THEN ft.num_discentes_matriculados ELSE 1 END) ELSE 0 END) AS peso_total "
                        f"{joins_sql} WHERE {where_sql} "
                        "GROUP BY ds.ano, ds.periodo, ds.rotulo_semestre "
                        "ORDER BY ds.ano ASC, ds.periodo ASC"
                    ),
                    params,
                ).mappings().all()

                depto_rows = session.execute(
                    text(
                        "SELECT "
                        "dep.codigo_sigla, "
                        "dep.nome, "
                        "COUNT(*) AS total_turmas, "
                        "COALESCE(SUM(ft.num_discentes_matriculados), 0) AS total_matriculados, "
                        "COALESCE(SUM(ft.num_aprovados), 0) AS total_aprovados, "
                        "COALESCE(SUM(ft.num_reprovados), 0) AS total_reprovados, "
                        "AVG(ft.media_notas) AS media_notas "
                        f"{joins_sql} WHERE {where_sql} "
                        "GROUP BY dep.codigo_sigla, dep.nome "
                        "ORDER BY total_matriculados DESC, dep.codigo_sigla ASC"
                    ),
                    params,
                ).mappings().all()

                disc_rows = session.execute(
                    text(
                        "SELECT "
                        "disc.codigo, "
                        "disc.nome, "
                        "dep.codigo_sigla AS departamento, "
                        "COUNT(*) AS total_turmas, "
                        "COALESCE(SUM(ft.num_discentes_matriculados), 0) AS total_matriculados, "
                        "COALESCE(SUM(ft.num_aprovados), 0) AS total_aprovados, "
                        "COALESCE(SUM(ft.num_reprovados), 0) AS total_reprovados, "
                        "AVG(ft.media_notas) AS media_notas "
                        f"{joins_sql} WHERE {where_sql} "
                        "GROUP BY disc.codigo, disc.nome, dep.codigo_sigla "
                        "ORDER BY total_matriculados DESC, disc.codigo ASC LIMIT 12"
                    ),
                    params,
                ).mappings().all()
        except SQLAlchemyError as exc:
            return {
                "dw_status": {
                    "tables_ready": False,
                    "has_data": False,
                    "total_rows_dw": 0,
                    "missing_tables": [],
                    "is_local_fallback": self.connection.is_local_fallback,
                    "database": self.connection.database,
                    "message": f"Erro ao consultar PostgreSQL DW: {exc}",
                },
                "summary": empty_summary,
                "by_semester": [],
                "by_department": [],
                "by_discipline": [],
            }

        def _rates(aprov: int, reprov: int, matric: int) -> tuple[float | None, float | None]:
            # A taxa é calculada sobre os alunos com nota (aprovados + reprovados). As turmas dos
            # CSVs da UFS não têm nota; usar os matriculados como base daria 0% para tudo.
            avaliados = aprov + reprov
            if avaliados <= 0:
                return None, None
            return round((aprov / avaliados) * 100, 2), round((reprov / avaliados) * 100, 2)

        tot_aprov = int(summary_row["total_aprovados"] or 0)
        tot_reprov = int(summary_row["total_reprovados"] or 0)
        tot_matric = int(summary_row["total_matriculados"] or 0)
        taxa_aprov, taxa_reprov = _rates(tot_aprov, tot_reprov, tot_matric)
        peso_total = float(summary_row["peso_total"] or 0)
        media_geral = (
            round(float(summary_row["soma_ponderada"]) / peso_total, 2)
            if peso_total > 0
            else None
        )

        by_semester = []
        for row in semester_rows:
            ap = int(row["total_aprovados"] or 0)
            rp = int(row["total_reprovados"] or 0)
            mt = int(row["total_matriculados"] or 0)
            t_ap, t_rp = _rates(ap, rp, mt)
            peso = float(row["peso_total"] or 0)
            avg_nota = round(float(row["soma_ponderada"]) / peso, 2) if peso > 0 else None
            by_semester.append(
                {
                    "ano": int(row["ano"]),
                    "periodo": int(row["periodo"]),
                    "rotulo_semestre": str(row["rotulo_semestre"]),
                    "total_turmas": int(row["total_turmas"]),
                    "total_matriculados": mt,
                    "total_aprovados": ap,
                    "total_reprovados": rp,
                    "taxa_aprovacao": t_ap,
                    "taxa_reprovacao": t_rp,
                    "media_notas": avg_nota,
                }
            )

        by_department = []
        for row in depto_rows:
            ap = int(row["total_aprovados"] or 0)
            rp = int(row["total_reprovados"] or 0)
            mt = int(row["total_matriculados"] or 0)
            t_ap, t_rp = _rates(ap, rp, mt)
            by_department.append(
                {
                    "codigo_sigla": str(row["codigo_sigla"]),
                    "nome": str(row["nome"]),
                    "total_turmas": int(row["total_turmas"]),
                    "total_matriculados": mt,
                    "total_aprovados": ap,
                    "total_reprovados": rp,
                    "taxa_aprovacao": t_ap,
                    "taxa_reprovacao": t_rp,
                    "media_notas": round(float(row["media_notas"]), 2)
                    if row["media_notas"] is not None
                    else None,
                }
            )

        by_discipline = []
        for row in disc_rows:
            ap = int(row["total_aprovados"] or 0)
            rp = int(row["total_reprovados"] or 0)
            mt = int(row["total_matriculados"] or 0)
            t_ap, t_rp = _rates(ap, rp, mt)
            by_discipline.append(
                {
                    "codigo": str(row["codigo"]),
                    "nome": str(row["nome"]),
                    "departamento": str(row["departamento"]),
                    "total_turmas": int(row["total_turmas"]),
                    "total_matriculados": mt,
                    "total_aprovados": ap,
                    "total_reprovados": rp,
                    "taxa_aprovacao": t_ap,
                    "taxa_reprovacao": t_rp,
                    "media_notas": round(float(row["media_notas"]), 2)
                    if row["media_notas"] is not None
                    else None,
                }
            )

        return {
            "dw_status": {
                "tables_ready": True,
                "has_data": total_rows_dw > 0,
                "total_rows_dw": total_rows_dw,
                "missing_tables": [],
                "is_local_fallback": self.connection.is_local_fallback,
                "database": self.connection.database,
                "message": (
                    f"{total_rows_dw} registro(s) carregado(s) em fato_turma."
                    if total_rows_dw > 0
                    else "Esquema Estrela criado, mas fato_turma está vazia. Execute a carga ETL no Apache Hop."
                ),
            },
            "summary": {
                "total_turmas": int(summary_row["total_turmas"] or 0),
                "total_matriculados": tot_matric,
                "total_aprovados": tot_aprov,
                "total_reprovados": tot_reprov,
                "taxa_aprovacao": taxa_aprov,
                "taxa_reprovacao": taxa_reprov,
                "media_geral": media_geral,
            },
            "by_semester": by_semester,
            "by_department": by_department,
            "by_discipline": by_discipline,
        }

    def list_fact_rows(
        self,
        *,
        departamento: str | None = None,
        disciplina: str | None = None,
        ano_inicio: int = 2020,
        ano_fim: int = 2026,
        fonte_origem: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Lista os registros detalhados da fato_turma unidos às 4 dimensões."""
        ready, prefix, _ = self._detect_schema_prefix()
        if not ready or prefix is None:
            return []

        where_sql, params = self._build_where(
            departamento=departamento,
            disciplina=disciplina,
            ano_inicio=ano_inicio,
            ano_fim=ano_fim,
            fonte_origem=fonte_origem,
        )
        params["limit"] = max(1, min(limit, 200))

        stmt = text(
            f"SELECT "
            f"ft.id_fato, "
            f"COALESCE(ds.rotulo_semestre, CAST(ds.ano AS TEXT) || '.' || CAST(ds.periodo AS TEXT)) AS semestre, "
            f"dep.codigo_sigla AS departamento, "
            f"disc.codigo AS cod_disciplina, "
            f"disc.nome AS disciplina, "
            f"prof.nome AS professor, "
            f"ft.codigo_turma, "
            f"ft.fonte_origem, "
            f"ft.num_discentes_matriculados, "
            f"ft.media_notas, "
            f"ft.num_aprovados, "
            f"ft.num_reprovados "
            f"FROM {prefix}fato_turma ft "
            f"JOIN {prefix}dim_semestre ds ON ds.sk_semestre = ft.sk_semestre "
            f"JOIN {prefix}dim_departamento dep ON dep.sk_departamento = ft.sk_departamento "
            f"JOIN {prefix}dim_disciplina disc ON disc.sk_disciplina = ft.sk_disciplina "
            f"JOIN {prefix}dim_professor prof ON prof.sk_professor = ft.sk_professor "
            f"WHERE {where_sql} "
            f"ORDER BY ds.ano DESC, ds.periodo DESC, dep.codigo_sigla ASC, disc.codigo ASC "
            f"LIMIT :limit"
        )
        with self.connection.get_session() as session:
            return [
                {
                    **dict(row),
                    "media_notas": float(row["media_notas"])
                    if row["media_notas"] is not None
                    else None,
                }
                for row in session.execute(stmt, params).mappings()
            ]
