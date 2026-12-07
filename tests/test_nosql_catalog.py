"""Testes das restrições relacionais nas 12 coleções do catálogo (Parte 2 - MongoDB)."""

from __future__ import annotations

import unittest
from pathlib import Path

from pymongo.errors import WriteError

from src.infrastructure import Config, MongoConnection
from src.repositories.nosql.foreign_keys import FOREIGN_KEYS, foreign_keys_to
from src.repositories.nosql.mongo_schema_validators import (
    COLLECTION_INDEXES,
    COLLECTION_SCHEMAS,
    CORE_COLLECTION_SCHEMAS,
)
from src.services.nosql_catalog_service import CatalogService
from src.services.nosql_errors import (
    NoSQLDomainError,
    NoSQLIntegrityError,
    NoSQLNotFoundError,
)
from src.services.nosql_service import NoSQLService
from src.services.script_loader import ScriptLoader

ROOT = Path(__file__).resolve().parents[1]
MAPPING_DOC = ROOT / "docs" / "MAPEAMENTO_NOSQL.md"


class TestRegistry(unittest.TestCase):
    """Cobertura estrutural: as 16 tabelas, as FKs e os índices que as sustentam."""

    def test_sixteen_collections_are_mapped(self) -> None:
        self.assertEqual(len(COLLECTION_SCHEMAS), 16)
        self.assertEqual(len(CORE_COLLECTION_SCHEMAS), 4)
        self.assertEqual(set(COLLECTION_SCHEMAS), set(COLLECTION_INDEXES))

    def test_every_foreign_key_uses_declared_fields_and_indexed_targets(self) -> None:
        for fk in FOREIGN_KEYS:
            source = COLLECTION_SCHEMAS[fk.collection]["$jsonSchema"]["properties"]
            target = COLLECTION_SCHEMAS[fk.ref_collection]["$jsonSchema"]["properties"]
            for name in fk.fields:
                self.assertIn(name, source, fk.label)
            for name in fk.ref_fields:
                self.assertIn(name, target, fk.label)

            # a chave referenciada precisa ser única (como a PK/UNIQUE exigida por uma FK no SQL)
            unique_keys = [
                [key for key, _ in spec["keys"]]
                for spec in COLLECTION_INDEXES[fk.ref_collection]
                if spec.get("unique") and not spec.get("partialFilterExpression")
            ]
            self.assertIn(list(fk.ref_fields), unique_keys, f"{fk.label}: destino sem índice único")

            # e há um índice cujas primeiras chaves são as da FK (consulta de dependentes)
            leading = [
                [key for key, _ in spec["keys"]][: len(fk.fields)]
                for spec in COLLECTION_INDEXES[fk.collection]
            ]
            self.assertIn(list(fk.fields), leading, f"{fk.label}: sem índice de busca")

    def test_every_collection_is_documented_in_the_mapping(self) -> None:
        text = MAPPING_DOC.read_text(encoding="utf-8")
        for collection in COLLECTION_SCHEMAS:
            self.assertIn(f"`{collection}`", text, collection)
        for fk in FOREIGN_KEYS:
            self.assertIn(fk.name, text, f"FK {fk.name} não está no documento de mapeamento")


class _CatalogBase(unittest.TestCase):
    def setUp(self) -> None:
        self.mongo = MongoConnection(Config(use_local_fallback=True))
        self.nosql = NoSQLService(self.mongo)
        self.catalog = CatalogService(self.mongo, integrity=self.nosql.integrity)
        ScriptLoader(self.mongo, nosql_service=self.nosql, catalog_service=self.catalog).load_file()

    def tearDown(self) -> None:
        self.mongo.close()

    def count(self, name: str) -> int:
        return self.mongo.get_collection(name).count_documents({})


class TestKeyNotNullAndDomain(_CatalogBase):
    def test_primary_key_and_unique_constraints(self) -> None:
        with self.assertRaises(NoSQLIntegrityError):  # PK duplicada
            self.catalog.insert("departamentos", {"cod_depto": "DMA", "nome": "Outro"})
        with self.assertRaises(NoSQLIntegrityError):  # UNIQUE(cod_disc, numero, semestre, ano)
            self.catalog.insert(
                "turmas",
                {"id_turma": 100, "cod_disc": "COMP0212", "numero": 1, "ano": 2017, "semestre": 2},
            )
        with self.assertRaises(NoSQLIntegrityError):  # PK composta de plano (mat_estudante, ano)
            self.catalog.insert("planos", {"mat_estudante": "E103", "ano": 2018})
        with self.assertRaises(NoSQLIntegrityError):  # UNIQUE(cpf) do professor
            self.catalog.insert("professores", {"mat_professor": "P2000", "cpf": "11111111100"})

    def test_unique_ignores_null_like_sql(self) -> None:
        # numero nulo: o UNIQUE composto não se aplica (NULL nunca é igual a NULL no SQL)
        base = {"cod_disc": "COMP0212", "ano": 2019, "semestre": 1}
        self.catalog.insert("turmas", {"id_turma": 100, **base})
        self.catalog.insert("turmas", {"id_turma": 101, **base})
        self.assertEqual(self.count("turmas"), 29)
        # professores sem CPF também podem se repetir
        self.catalog.insert("professores", {"mat_professor": "P2001"})
        self.catalog.insert("professores", {"mat_professor": "P2002"})

    def test_not_null_and_domain_in_pydantic(self) -> None:
        cases = [
            ("departamentos", {"cod_depto": "DXX"}),  # nome é NOT NULL
            ("departamentos", {"cod_depto": "DXX", "nome": "X", "orcamento": 0}),  # CHECK > 0
            ("disciplinas", {"cod_disc": "XX1", "nome": "X", "creditos": 12}),  # CHECK 1..11
            ("disciplinas", {"cod_disc": "XX1", "nome": "X", "creditos": 0}),
            ("professores", {"mat_professor": "P9", "formacao": "Pós-doc"}),  # enum
            ("professores", {"mat_professor": "P9", "tipo_jornada_trabalho": "30h"}),
            ("cursa", {"mat_estudante": "E101", "id_turma": 1, "nota": 10.5}),
            ("horarios", {"id_horario": 1, "dia": "Segunda"}),  # slot é NOT NULL
            ("semestres", {"ano": 2030, "semestre": 1, "data_inicio": "2030-06-01", "data_fom": "2030-01-01"}),
            ("salas", {"id_sala": 1, "campo_inventado": "x"}),  # coluna que não existe
        ]
        for collection, payload in cases:
            with self.subTest(collection=collection, payload=payload):
                with self.assertRaises(NoSQLDomainError):
                    self.catalog.insert(collection, payload)

    def test_not_null_and_domain_also_enforced_by_mongo_jsonschema(self) -> None:
        """Camada 3: mesmo escrevendo direto na coleção, o banco rejeita documento inválido."""
        raw = {
            "disciplinas": {"cod_disc": "RAW1", "nome": "X", "creditos": 99},
            "professores": {"mat_professor": "PRAW", "formacao": "Pós-doc"},
            "departamentos": {"cod_depto": "RAW"},  # sem nome
            "turmas": {"id_turma": "texto", "cod_disc": "COMP0212"},
            "cursa": {"mat_estudante": "E101", "id_turma": 1, "nota": 11},
            "salas": {"id_sala": 1, "extra": 1},
        }
        for collection, document in raw.items():
            with self.subTest(collection=collection):
                with self.assertRaises(WriteError):
                    self.mongo.get_collection(collection).insert_one(document)


class TestReferentialIntegrity(_CatalogBase):
    def test_insert_requires_existing_references(self) -> None:
        bad = [
            ("turmas", {"id_turma": 100, "cod_disc": "NAOEXIS", "numero": 1, "ano": 2017, "semestre": 2}),
            ("turmas", {"id_turma": 100, "cod_disc": "COMP0212", "numero": 9, "ano": 2030, "semestre": 1}),
            ("leciona", {"id_turma": 1, "mat_professor": "P404"}),
            ("cursa", {"mat_estudante": "E404", "id_turma": 1}),
            ("professores", {"mat_professor": "P2000", "departamento": "XXXXX"}),
            ("professores", {"mat_professor": "P2000", "cpf": "99999999999"}),
            ("disciplinas", {"cod_disc": "ZZ1", "nome": "Z", "pre_req": "NAOEXIS"}),
            ("planos", {"mat_estudante": "E101", "ano": 2030, "id_projeto": 99}),
            ("alocacoes", {"id_turma": 1, "id_horario": 77}),
        ]
        for collection, payload in bad:
            with self.subTest(collection=collection, payload=payload):
                with self.assertRaises(NoSQLIntegrityError):
                    self.catalog.insert(collection, payload)

    def test_composite_fk_is_skipped_when_any_column_is_null(self) -> None:
        # (ano, semestre) nulos: a FK composta não é checada (MATCH SIMPLE)
        self.catalog.insert("turmas", {"id_turma": 100, "cod_disc": "COMP0212", "numero": 7})

    def test_update_checks_references_and_keeps_keys_immutable(self) -> None:
        with self.assertRaises(NoSQLIntegrityError):
            self.catalog.update("departamentos", {"cod_depto": "DMA"}, {"chefe": "P404"})
        with self.assertRaises(NoSQLIntegrityError):  # ON UPDATE CASCADE vira "chave imutável"
            self.catalog.update("turmas", {"id_turma": 1}, {"id_turma": 500})
        with self.assertRaises(NoSQLNotFoundError):
            self.catalog.update("turmas", {"id_turma": 999}, {"numero": 2})
        updated = self.catalog.update("departamentos", {"cod_depto": "DMA"}, {"nome": "Matemática"})
        self.assertEqual(updated["nome"], "Matemática")
        self.assertEqual(updated["chefe"], "P600")  # o que não mudou foi preservado
        cleared = self.catalog.update("departamentos", {"cod_depto": "DMA"}, {"chefe": None})
        self.assertNotIn("chefe", cleared)

    def test_on_delete_set_null_professor(self) -> None:
        removed = self.catalog.delete("professores", {"mat_professor": "P100"})
        # leciona.mat_professor -> CASCADE: P100 lecionava 4 turmas
        self.assertEqual(removed, {"professores": 1, "leciona": 4})
        self.assertEqual(self.count("leciona"), 22 - 4)
        # departamentos.chefe e planos.mat_professor -> SET NULL
        self.assertNotIn("chefe", self.mongo.get_collection("departamentos").find_one({"cod_depto": "DCOMP"}))
        self.assertEqual(self.count("planos"), 6)
        for plano in self.mongo.get_collection("planos").find():
            self.assertNotEqual(plano.get("mat_professor"), "P100")

    def test_on_delete_cascade_through_disciplina_turma_leciona_cursa(self) -> None:
        removed = self.catalog.delete("disciplinas", {"cod_disc": "COMP0212"})
        self.assertEqual(removed["disciplinas"], 1)
        self.assertEqual(removed["turmas"], 1)  # turma 1
        self.assertEqual(removed["leciona"], 1)
        self.assertNotIn("COMP0212", [d["cod_disc"] for d in self.mongo.get_collection("turmas").find()])
        # disciplinas.pre_req -> SET NULL: COMP0213 dependia de COMP0212
        comp0213 = self.mongo.get_collection("disciplinas").find_one({"cod_disc": "COMP0213"})
        self.assertNotIn("pre_req", comp0213)

    def test_on_delete_restrict_blocks_and_changes_nothing(self) -> None:
        before = {name: self.count(name) for name in COLLECTION_SCHEMAS}
        with self.assertRaises(NoSQLIntegrityError):  # turmas.(ano, semestre) -> NO ACTION
            self.catalog.delete("semestres", {"ano": 2017, "semestre": 2})
        # estudante com vínculo: bloqueado pela regra do NoSQLService (RESTRICT)
        with self.assertRaises(NoSQLIntegrityError):
            self.nosql.delete_estudante("E103")
        after = {name: self.count(name) for name in COLLECTION_SCHEMAS}
        self.assertEqual(before, after)

    def test_restrict_inside_a_cascade_aborts_before_any_change(self) -> None:
        sala = self.catalog.insert("salas", {"id_sala": 1, "descricao": "Sala 1"})
        self.catalog.insert("horarios", {"id_horario": 1, "dia": "Segunda", "slot": 1})
        self.catalog.insert("alocacoes", {"id_turma": 1, "id_horario": 1, "id_sala": sala["id_sala"]})
        with self.assertRaises(NoSQLIntegrityError):  # alocacoes.id_sala -> RESTRICT
            self.catalog.delete("salas", {"id_sala": 1})
        # alocacoes.id_turma -> CASCADE: remover a turma leva a alocação junto
        removed = self.catalog.delete("turmas", {"id_turma": 1})
        self.assertEqual(removed["alocacoes"], 1)
        self.assertEqual(self.count("alocacoes"), 0)

    def test_core_deletes_apply_catalog_foreign_keys(self) -> None:
        # estudante novo, sem vínculo, com nota em turma: CASCADE em cursa
        self.nosql.create_usuario(
            __import__("src.domain.models_nosql", fromlist=["UsuarioNoSQLCreate"]).UsuarioNoSQLCreate(
                cpf="55555555501", nome="Novo Aluno", login="novoaluno"
            )
        )
        from src.domain.models_nosql import EstudanteNoSQLCreate

        self.nosql.create_estudante(
            EstudanteNoSQLCreate(matricula="E900", usuario_cpf="55555555501", ano_ingresso=2025)
        )
        self.catalog.insert("cursa", {"mat_estudante": "E900", "id_turma": 1, "nota": 8.0})
        self.nosql.delete_estudante("E900")
        self.assertIsNone(self.mongo.get_collection("cursa").find_one({"mat_estudante": "E900"}))

        # estudante com plano: RESTRICT (PK do plano não pode ficar sem estudante)
        self.nosql.create_estudante(
            EstudanteNoSQLCreate(matricula="E901", usuario_cpf="55555555501", ano_ingresso=2025)
        )
        self.catalog.insert("planos", {"mat_estudante": "E901", "ano": 2025})
        with self.assertRaises(NoSQLIntegrityError):
            self.nosql.delete_estudante("E901")

        # usuário que também é professor: professores.cpf -> SET NULL
        self.nosql.delete_usuario("11111111100")
        prof = self.mongo.get_collection("professores").find_one({"mat_professor": "P100"})
        self.assertNotIn("cpf", prof)

    def test_every_fk_has_a_documented_delete_rule(self) -> None:
        for fk in FOREIGN_KEYS:
            self.assertIn(fk.on_delete, {"RESTRICT", "CASCADE", "SET NULL"}, fk.label)
        self.assertEqual(len(foreign_keys_to("professores")), 3)


if __name__ == "__main__":
    unittest.main()
