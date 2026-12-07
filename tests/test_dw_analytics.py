"""Testes do serviço analítico e endpoints REST do Data Warehouse (Parte 3)."""

from __future__ import annotations

import unittest

from fastapi.testclient import TestClient
from sqlalchemy import text

from src.api.dependencies import AppRuntime
from src.api.main import create_app
from src.infrastructure import Config

DW_TEST_DDL = (
    """
    CREATE TABLE dim_professor (
        sk_professor INTEGER PRIMARY KEY,
        nome TEXT NOT NULL,
        tipo_jornada TEXT,
        formacao TEXT,
        departamento_lotacao TEXT
    )
    """,
    """
    CREATE TABLE dim_disciplina (
        sk_disciplina INTEGER PRIMARY KEY,
        codigo TEXT NOT NULL,
        nome TEXT NOT NULL,
        departamento_responsavel TEXT,
        cr_total INTEGER
    )
    """,
    """
    CREATE TABLE dim_departamento (
        sk_departamento INTEGER PRIMARY KEY,
        codigo_sigla TEXT NOT NULL,
        nome TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE dim_semestre (
        sk_semestre INTEGER PRIMARY KEY,
        ano INTEGER NOT NULL,
        periodo INTEGER NOT NULL,
        rotulo_semestre TEXT
    )
    """,
    """
    CREATE TABLE fato_turma (
        id_fato INTEGER PRIMARY KEY,
        sk_professor INTEGER NOT NULL REFERENCES dim_professor(sk_professor),
        sk_disciplina INTEGER NOT NULL REFERENCES dim_disciplina(sk_disciplina),
        sk_departamento INTEGER NOT NULL REFERENCES dim_departamento(sk_departamento),
        sk_semestre INTEGER NOT NULL REFERENCES dim_semestre(sk_semestre),
        codigo_turma TEXT,
        fonte_origem TEXT,
        num_discentes_matriculados INTEGER,
        media_notas REAL,
        num_aprovados INTEGER,
        num_reprovados INTEGER
    )
    """,
)


class TestDWAnalytics(unittest.TestCase):
    def setUp(self) -> None:
        cfg = Config(use_local_fallback=True, sqlite_in_memory=True)
        self.runtime = AppRuntime(config=cfg)
        self.app = create_app(runtime=self.runtime)
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.runtime.close()

    def _populate_star_schema(self) -> None:
        with self.runtime.pg_dw.get_session() as session:
            for ddl in DW_TEST_DDL:
                session.execute(text(ddl))
            session.execute(
                text(
                    "INSERT INTO dim_departamento VALUES "
                    "(1, 'DCOMP', 'Departamento de Computação'), "
                    "(2, 'DMA', 'Departamento de Matemática')"
                )
            )
            session.execute(
                text(
                    "INSERT INTO dim_disciplina VALUES "
                    "(1, 'COMP0311', 'Banco de Dados', 'DCOMP', 4), "
                    "(2, 'MAT0064', 'Cálculo I', 'DMA', 4)"
                )
            )
            session.execute(
                text(
                    "INSERT INTO dim_professor VALUES "
                    "(1, 'Prof. André Britto', 'DE', 'Doutorado', 'DCOMP'), "
                    "(2, 'Prof. Gauss', '40h', 'Doutorado', 'DMA')"
                )
            )
            session.execute(
                text(
                    "INSERT INTO dim_semestre VALUES "
                    "(1, 2020, 1, '2020.1'), "
                    "(2, 2023, 2, '2023.2'), "
                    "(3, 2026, 1, '2026.1')"
                )
            )
            session.execute(
                text(
                    "INSERT INTO fato_turma VALUES "
                    "(1, 1, 1, 1, 1, 'T01', 'CSV_UFS', 40, 7.5, 32, 8), "
                    "(2, 1, 1, 1, 2, 'T01', 'PostgreSQL', 50, 8.2, 45, 5), "
                    "(3, 2, 2, 2, 3, 'T02', 'CSV_UFS', 60, 6.0, 36, 24)"
                )
            )

    def test_empty_dw_reports_awaiting_hop_without_fake_data(self) -> None:
        filters_res = self.client.get("/api/dw/filters")
        self.assertEqual(filters_res.status_code, 200)
        self.assertFalse(filters_res.json()["tables_ready"])

        overview_res = self.client.get("/api/dw/overview")
        self.assertEqual(overview_res.status_code, 200)
        payload = overview_res.json()
        self.assertFalse(payload["dw_status"]["tables_ready"])
        self.assertFalse(payload["dw_status"]["has_data"])
        self.assertEqual(payload["summary"]["total_turmas"], 0)
        self.assertEqual(payload["by_semester"], [])

    def test_populated_dw_aggregations_and_filters_2020_to_2026(self) -> None:
        self._populate_star_schema()

        filters_res = self.client.get("/api/dw/filters")
        self.assertEqual(filters_res.status_code, 200)
        self.assertTrue(filters_res.json()["tables_ready"])
        self.assertEqual(len(filters_res.json()["departamentos"]), 2)
        self.assertEqual(filters_res.json()["fontes_origem"], ["CSV_UFS", "PostgreSQL"])

        # Visão completa 2020–2026
        all_res = self.client.get("/api/dw/overview?ano_inicio=2020&ano_fim=2026")
        self.assertEqual(all_res.status_code, 200)
        data = all_res.json()
        self.assertTrue(data["dw_status"]["has_data"])
        self.assertEqual(data["summary"]["total_turmas"], 3)
        self.assertEqual(data["summary"]["total_matriculados"], 150)
        self.assertEqual(data["summary"]["total_aprovados"], 113)
        self.assertEqual(data["summary"]["total_reprovados"], 37)
        self.assertAlmostEqual(data["summary"]["taxa_aprovacao"], 75.33, places=2)
        self.assertEqual(
            [s["rotulo_semestre"] for s in data["by_semester"]],
            ["2020.1", "2023.2", "2026.1"],
        )

        # Filtro por departamento DCOMP
        dcomp_res = self.client.get("/api/dw/overview?departamento=DCOMP")
        self.assertEqual(dcomp_res.status_code, 200)
        dcomp_data = dcomp_res.json()
        self.assertEqual(dcomp_data["summary"]["total_turmas"], 2)
        self.assertEqual(dcomp_data["summary"]["total_matriculados"], 90)

        # Filtro por disciplina MAT0064
        mat_turmas = self.client.get("/api/dw/turmas?disciplina=MAT0064")
        self.assertEqual(mat_turmas.status_code, 200)
        rows = mat_turmas.json()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["departamento"], "DMA")
        self.assertEqual(rows[0]["semestre"], "2026.1")

    def test_turmas_sem_nota_nao_diluem_a_taxa_de_aprovacao(self) -> None:
        self._populate_star_schema()
        # Turma vinda dos CSVs da UFS: tem matriculados, mas nenhuma nota
        with self.runtime.pg_dw.get_session() as session:
            session.execute(text("INSERT INTO fato_turma VALUES (4, 1, 2, 2, 2, 'T09', 'UFS', 500, NULL, NULL, NULL)"))

        data = self.client.get("/api/dw/overview?ano_inicio=2020&ano_fim=2026").json()
        self.assertEqual(data["summary"]["total_matriculados"], 650)
        self.assertAlmostEqual(data["summary"]["taxa_aprovacao"], 75.33, places=2)

        # Só com turmas sem nota no filtro, a taxa fica vazia em vez de 0%
        so_ufs = self.client.get("/api/dw/overview?fonte_origem=UFS").json()
        self.assertEqual(so_ufs["summary"]["total_turmas"], 1)
        self.assertIsNone(so_ufs["summary"]["taxa_aprovacao"])
        self.assertIsNone(so_ufs["summary"]["media_geral"])

        # Os filtros oferecem todos os anos do DW, não só 2020–2026
        self.assertEqual(self.client.get("/api/dw/filters").json()["anos"], [2020, 2023, 2026])


if __name__ == "__main__":
    unittest.main()
