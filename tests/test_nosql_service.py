"""Testes unitários da camada NoSQL (Parte 2) garantindo restrições relacionais no MongoDB."""

from __future__ import annotations

import unittest
from datetime import date

from pydantic import ValidationError

from src.domain.models_nosql import (
    CursoNoSQLCreate,
    EstudanteNoSQLCreate,
    UsuarioNoSQLCreate,
    VinculoNoSQLCreate,
    VinculoNoSQLUpdate,
)
from src.infrastructure import Config, MongoConnection
from src.services.nosql_service import (
    NoSQLDomainError,
    NoSQLIntegrityError,
    NoSQLService,
)


class TestNoSQLService(unittest.TestCase):
    def setUp(self) -> None:
        cfg = Config(use_local_fallback=True)
        self.mongo = MongoConnection(cfg)
        self.service = NoSQLService(self.mongo)

    def tearDown(self) -> None:
        self.mongo.close()

    def test_full_crud_and_referential_integrity(self) -> None:
        u = self.service.create_usuario(
            UsuarioNoSQLCreate(
                cpf="333.333.333-01",
                nome="Grace Hopper",
                email=["grace@ufs.br"],
                login="grace",
            )
        )
        self.assertEqual(u.cpf, "33333333301")

        c = self.service.create_curso(
            CursoNoSQLCreate(
                codigo="CC-VESP",
                nome="Ciência da Computação",
                grau="Bacharelado",
                turno="Vespertino",
                nivel="Graduação",
            )
        )
        self.assertEqual(c.codigo, "CC-VESP")

        est = self.service.create_estudante(
            EstudanteNoSQLCreate(
                matricula="E501",
                usuario_cpf="33333333301",
                mc=9.2,
                ano_ingresso=2024,
            )
        )
        self.assertEqual(est.matricula, "E501")

        vinc = self.service.create_vinculo(
            VinculoNoSQLCreate(
                id_vinculo="V-501",
                estudante_matricula="E501",
                curso_codigo="CC-VESP",
                data_entrada=date(2024, 3, 1),
                status="Ativo",
            )
        )
        self.assertEqual(vinc.status, "Ativo")

        # ON DELETE RESTRICT: não permite apagar usuário/estudante/curso com dependentes
        with self.assertRaises(NoSQLIntegrityError):
            self.service.delete_usuario("33333333301")
        with self.assertRaises(NoSQLIntegrityError):
            self.service.delete_estudante("E501")
        with self.assertRaises(NoSQLIntegrityError):
            self.service.delete_curso("CC-VESP")

        # Atualiza vínculo e remove em ordem topológica inversa
        updated = self.service.update_vinculo(
            "V-501",
            VinculoNoSQLUpdate(status="Graduado", data_saida=date(2026, 6, 30)),
        )
        self.assertEqual(updated.status, "Graduado")

        self.service.delete_vinculo("V-501")
        self.service.delete_estudante("E501")
        self.service.delete_curso("CC-VESP")
        self.service.delete_usuario("33333333301")
        self.assertEqual(self.service.list_usuarios(), [])

    def test_rejects_missing_fk_duplicate_keys_and_domain_violations(self) -> None:
        with self.assertRaises(NoSQLIntegrityError):
            self.service.create_estudante(
                EstudanteNoSQLCreate(
                    matricula="E999",
                    usuario_cpf="99999999999",
                    mc=8.0,
                    ano_ingresso=2025,
                )
            )

        with self.assertRaises(ValidationError):
            EstudanteNoSQLCreate(
                matricula="E888",
                usuario_cpf="11111111111",
                mc=12.5,  # fora do domínio [0, 10]
                ano_ingresso=2025,
            )

        with self.assertRaises(ValidationError):
            VinculoNoSQLCreate(
                id_vinculo="V-BAD",
                estudante_matricula="E101",
                curso_codigo="CC",
                status="Suspenso",  # type: ignore[arg-type]
            )

        # Data de saída anterior à entrada durante update parcial (vínculo 3 = E103 no curso 1)
        self.service.seed_sample_data()
        self.service.update_vinculo("3", VinculoNoSQLUpdate(data_entrada=date(2022, 3, 1)))
        with self.assertRaises(NoSQLDomainError):
            self.service.update_vinculo(
                "3",
                VinculoNoSQLUpdate(data_saida=date(2020, 1, 1)),
            )


if __name__ == "__main__":
    unittest.main()
