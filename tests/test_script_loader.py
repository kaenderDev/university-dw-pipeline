"""Testes da carga do script original ``universidade`` nas 16 coleções do MongoDB."""

from __future__ import annotations

import unittest
from datetime import date
from pathlib import Path

from src.domain.models_nosql import UsuarioNoSQLCreate
from src.infrastructure import Config, MongoConnection
from src.infrastructure.mongo_mock import _json_schema_errors
from src.repositories.nosql.mongo_schema_validators import COLLECTION_SCHEMAS
from src.services.nosql_service import NoSQLService
from src.services.script_loader import LOAD_ORDER, ScriptLoader, ScriptLoadError
from src.services.sql_script_parser import (
    ScriptParseError,
    parse_script_file,
    parse_script_text,
)

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL_SCRIPT = ROOT / "schemas" / "universidade.sql"
ADAPTED_SCRIPT = ROOT / "sql" / "01_schema_relacional.sql"

# Linhas do script original (contagem por tabela)
EXPECTED_ROWS = {
    "usuarios": 28,
    "departamentos": 6,
    "professores": 15,
    "estudantes": 13,
    "cursos": 5,
    "vinculos": 13,
    "projetos": 5,
    "planos": 6,
    "disciplinas": 19,
    "semestres": 2,
    "salas": 0,
    "horarios": 0,
    "turmas": 27,
    "leciona": 22,
    "cursa": 77,
    "alocacoes": 0,
}


class TestScriptParser(unittest.TestCase):
    def test_parses_quirks_of_the_original_script(self) -> None:
        parsed = parse_script_text(
            """
            INSERT INTO universidade.usuario
                VALUES ('1', 'Fulano', '1972/08/3', '{a@x.com, "b@x.com"}', NULL, 'fu', 's''1');
            insert into universidade.departamento values ('D1' , 'Depto', NULL, NULL,0);
            UPDATE universidade.departamento SET chefe = 'P1' WHERE cod_depto = 'D1';
            """
        )
        usuario = parsed.rows["usuario"][0]
        self.assertEqual(usuario["data_nascimento"], date(1972, 8, 3))
        self.assertEqual(usuario["email"], ["a@x.com", "b@x.com"])
        self.assertIsNone(usuario["telefone"])
        self.assertEqual(usuario["senha"], "s'1")
        self.assertEqual(parsed.rows["departamento"][0]["comissal"], 0)
        self.assertEqual(parsed.updates[0]["set"], {"chefe": "P1"})

    def test_rejects_unknown_table_and_wrong_arity(self) -> None:
        with self.assertRaises(ScriptParseError):
            parse_script_text("INSERT INTO universidade.coisa VALUES (1);")
        with self.assertRaises(ScriptParseError):
            parse_script_text("INSERT INTO universidade.sala VALUES (1, 'a', 'b');")

    def test_both_sql_files_carry_the_same_rows(self) -> None:
        original = parse_script_file(ORIGINAL_SCRIPT)
        adapted = parse_script_file(ADAPTED_SCRIPT)
        self.assertEqual(original.rows, adapted.rows)
        self.assertEqual(original.updates, adapted.updates)


class TestScriptLoader(unittest.TestCase):
    def setUp(self) -> None:
        self.mongo = MongoConnection(Config(use_local_fallback=True))
        self.service = NoSQLService(self.mongo)
        self.loader = ScriptLoader(self.mongo, nosql_service=self.service)

    def tearDown(self) -> None:
        self.mongo.close()

    def _count(self, name: str) -> int:
        return self.mongo.get_collection(name).count_documents({})

    def test_loads_every_row_of_the_original_script(self) -> None:
        report = self.loader.load_file(ORIGINAL_SCRIPT)
        self.assertEqual(report.inseridos, EXPECTED_ROWS)
        self.assertEqual(report.total_ja_existiam, 0)
        for collection, expected in EXPECTED_ROWS.items():
            self.assertEqual(self._count(collection), expected, collection)
        self.assertEqual({collection for _, collection in LOAD_ORDER}, set(EXPECTED_ROWS))

    def test_load_is_idempotent_and_keeps_crud_rows(self) -> None:
        self.loader.load_file(ORIGINAL_SCRIPT)
        again = self.loader.load_file(ORIGINAL_SCRIPT)
        self.assertEqual(again.total_inseridos, 0)
        self.assertEqual(again.ja_existiam["usuarios"], 28)
        self.assertEqual(again.atualizacoes, 0)
        for collection, expected in EXPECTED_ROWS.items():
            self.assertEqual(self._count(collection), expected, collection)

    def test_department_heads_come_from_the_update_statements(self) -> None:
        self.loader.load_file(ORIGINAL_SCRIPT)
        heads = {
            doc["cod_depto"]: doc.get("chefe")
            for doc in self.mongo.get_collection("departamentos").find()
        }
        self.assertEqual(heads["DCOMP"], "P100")
        self.assertEqual(heads["DMA"], "P600")
        self.assertEqual(heads["DECAT"], "P1100")
        self.assertEqual(heads["DFI"], "P1400")
        self.assertIsNone(heads["DCOM2"])
        self.assertIsNone(heads["DEL"])

    def test_loaded_documents_satisfy_the_jsonschema_of_each_collection(self) -> None:
        self.loader.load_file(ORIGINAL_SCRIPT)
        for collection, schema in COLLECTION_SCHEMAS.items():
            for doc in self.mongo.get_collection(collection).find():
                errors = _json_schema_errors(doc, schema["$jsonSchema"])
                self.assertEqual(errors, [], f"{collection}: {doc}")

    def test_documents_follow_the_conventions_the_etl_relies_on(self) -> None:
        """Contrato com a Parte 3: mesmas chaves naturais do Postgres e valores nulos ausentes."""
        self.loader.load_file(ORIGINAL_SCRIPT)
        prof = self.mongo.get_collection("professores").find_one({"mat_professor": "P100"})
        self.assertEqual(prof["departamento"], "DCOMP")
        self.assertEqual(prof["tipo_jornada_trabalho"], "20h")
        self.assertEqual(prof["formacao"], "Doutorado")
        self.assertNotIn("data_admissao", prof)  # NULL no script = campo ausente

        turma = self.mongo.get_collection("turmas").find_one({"id_turma": 13})
        self.assertEqual(
            (turma["cod_disc"], turma["numero"], turma["ano"], turma["semestre"]),
            ("COMP0326", 2, 2017, 2),
        )

        cursa = list(self.mongo.get_collection("cursa").find({"id_turma": 3}))
        notas = sorted(doc["nota"] for doc in cursa if "nota" in doc)
        self.assertEqual(len(cursa), 5)  # matriculados da turma 3
        self.assertEqual(notas, [2.5, 3.2, 7.0, 9.0])  # uma nota é NULL (E110)

    def test_aggregates_from_mongo_match_the_script(self) -> None:
        parsed = parse_script_file(ORIGINAL_SCRIPT)
        self.loader.load(parsed)
        for turma in parsed.rows["turma"]:
            expected = [r for r in parsed.rows["cursa"] if r["id_turma"] == turma["id_turma"]]
            stored = list(self.mongo.get_collection("cursa").find({"id_turma": turma["id_turma"]}))
            self.assertEqual(len(stored), len(expected))
            self.assertEqual(
                sum(1 for d in stored if d.get("nota", -1) >= 5),
                sum(1 for r in expected if r["nota"] is not None and r["nota"] >= 5),
            )

    def test_seed_endpoint_service_delegates_to_the_loader(self) -> None:
        created = self.service.seed_sample_data()
        self.assertEqual(created, EXPECTED_ROWS)

    def test_reports_rows_that_already_exist_with_different_content(self) -> None:
        """Dados de exemplo antigos no banco não podem passar despercebidos."""
        self.service.create_usuario(
            UsuarioNoSQLCreate(cpf="22222222201", nome="Ada Lovelace", login="ada.lovelace")
        )
        report = self.loader.load_file(ORIGINAL_SCRIPT)
        self.assertEqual(report.divergentes, ["usuarios {'cpf': '22222222201'}"])
        self.assertEqual(report.ja_existiam["usuarios"], 1)
        self.assertEqual(report.inseridos["usuarios"], 27)

    def test_clean_load_has_no_divergence(self) -> None:
        self.loader.load_file(ORIGINAL_SCRIPT)
        self.assertEqual(self.loader.load_file(ORIGINAL_SCRIPT).divergentes, [])

    def test_stops_with_context_when_script_breaks_a_constraint(self) -> None:
        broken = parse_script_text(
            """
            INSERT INTO universidade.leciona VALUES (99, 'P404');
            """
        )
        with self.assertRaises(ScriptLoadError) as ctx:
            self.loader.load(broken)
        self.assertEqual(ctx.exception.table, "leciona")
        self.assertEqual(self._count("leciona"), 0)


if __name__ == "__main__":
    unittest.main()
