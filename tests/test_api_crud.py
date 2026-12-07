"""Testes end-to-end da API REST para CRUD SQL (Parte 1) e CRUD NoSQL (Parte 2)."""

from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from src.api.dependencies import AppRuntime
from src.api.main import create_app
from src.infrastructure import Config


class TestApiCrud(unittest.TestCase):
    def setUp(self) -> None:
        cfg = Config(use_local_fallback=True, sqlite_in_memory=True)
        self.runtime = AppRuntime(config=cfg)
        self.app = create_app(runtime=self.runtime)
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.runtime.close()

    def test_sql_crud_lifecycle_and_integrity_responses(self) -> None:
        refs = self.client.get("/api/sql/referencias")
        self.assertEqual(refs.status_code, 200)
        self.assertGreaterEqual(len(refs.json()["departamentos"]), 1)

        # Criar usuário e professor
        res_u = self.client.post(
            "/api/sql/usuarios",
            json={
                "cpf": "12345678901",
                "nome": "Prof. Teste",
                "email": ["teste@ufs.br"],
                "login": "profteste",
            },
        )
        self.assertEqual(res_u.status_code, 201)

        res_p = self.client.post(
            "/api/sql/professores",
            json={
                "mat_professor": "P901",
                "cpf": "12345678901",
                "departamento": "DCOMP",
                "formacao": "Doutorado",
                "tipo_jornada_trabalho": "DE",
                "salario": 6000,
            },
        )
        self.assertEqual(res_p.status_code, 201)

        # Criação atômica de turma + leciona
        res_tc = self.client.post(
            "/api/sql/turmas/composto",
            json={
                "turma": {"cod_disc": "COMP0311", "numero": 1, "ano": 2026, "semestre": 1},
                "mat_professor": "P901",
            },
        )
        self.assertEqual(res_tc.status_code, 201)
        id_turma = res_tc.json()["turma"]["id_turma"]

        # Erro de FK inexistente retorna payload estruturado
        bad_prof = self.client.post(
            "/api/sql/professores",
            json={"mat_professor": "P902", "cpf": "99999999999", "departamento": "DCOMP"},
        )
        self.assertEqual(bad_prof.status_code, 404)
        self.assertEqual(bad_prof.json()["detail"]["error_type"], "not_found")

        # Delete em cascata / limpeza
        del_l = self.client.delete(f"/api/sql/leciona/{id_turma}/P901")
        self.assertEqual(del_l.status_code, 200)
        del_t = self.client.delete(f"/api/sql/turmas/{id_turma}")
        self.assertEqual(del_t.status_code, 200)

    def test_nosql_crud_and_friendly_integrity_domain_errors(self) -> None:
        seed_res = self.client.post("/api/nosql/seed")
        self.assertEqual(seed_res.status_code, 200)
        seeded = seed_res.json()
        self.assertEqual(seeded["usuarios"], 28)  # 15 professores + 13 estudantes do script
        self.assertEqual(seeded["turmas"], 27)
        self.assertEqual(seeded["cursa"], 77)

        # A carga é idempotente: repetir não duplica nada
        again = self.client.post("/api/nosql/seed").json()
        self.assertEqual(sum(again.values()), 0)

        # Apagar esvazia as 16 coleções e a carga seguinte repõe o script inteiro
        cleared = self.client.post("/api/nosql/limpar")
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(len(cleared.json()), 16)
        self.assertEqual(cleared.json()["cursa"], 77)
        self.assertEqual(sum(self.client.get("/api/nosql/colecoes").json().values()), 0)
        reloaded = self.client.post("/api/nosql/seed").json()
        self.assertEqual(reloaded, seeded)

        # As 16 coleções ficam visíveis (contagem e leitura das 12 do catálogo)
        counts = self.client.get("/api/nosql/colecoes").json()
        self.assertEqual(len(counts), 16)
        self.assertEqual(counts["professores"], 15)
        profs = self.client.get("/api/nosql/colecoes/professores").json()
        self.assertEqual(profs[0]["mat_professor"], "P100")
        self.assertEqual(self.client.get("/api/nosql/colecoes/inexistente").status_code, 404)

        # Erro de integridade referencial (FK inexistente)
        fk_err = self.client.post(
            "/api/nosql/estudantes",
            json={
                "matricula": "E777",
                "usuario_cpf": "00000000000",
                "mc": 8.0,
                "ano_ingresso": 2025,
            },
        )
        self.assertEqual(fk_err.status_code, 409)
        self.assertEqual(fk_err.json()["detail"]["error_type"], "integrity_error")
        self.assertEqual(fk_err.json()["detail"]["field"], "usuario_cpf")

        # Erro de domínio (status fora do Literal permitido)
        dom_err = self.client.post(
            "/api/nosql/vinculos",
            json={
                "id_vinculo": "V-INV",
                "estudante_matricula": "E101",
                "curso_codigo": "1",
                "status": "Invalido",
            },
        )
        self.assertEqual(dom_err.status_code, 422)
        self.assertEqual(dom_err.json()["detail"]["error_type"], "domain_error")

        # ON DELETE RESTRICT ao tentar excluir usuário com estudante vinculado
        restrict_err = self.client.delete("/api/nosql/usuarios/22222222201")
        self.assertEqual(restrict_err.status_code, 409)
        self.assertEqual(restrict_err.json()["detail"]["error_type"], "integrity_error")


if __name__ == "__main__":
    unittest.main()
