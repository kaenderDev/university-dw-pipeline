"""Testes unitários para modelos Pydantic (models_sql.py) e repositórios SQL."""

from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import text

from src.domain.models_sql import (
    Leciona,
    LecionaCreate,
    LecionaUpdate,
    Professor,
    ProfessorCreate,
    ProfessorUpdate,
    TipoFormacao,
    TipoJornada,
    Turma,
    TurmaCreate,
    TurmaUpdate,
    Usuario,
    UsuarioCreate,
    UsuarioUpdate,
)
from src.infrastructure import Config, PostgresConnection
from src.repositories.sql import (
    LecionaRepository,
    ProfessorRepository,
    TurmaRepository,
    UsuarioRepository,
)

SQLITE_DDL = (
    """
    CREATE TABLE departamento (
        cod_depto TEXT PRIMARY KEY,
        nome TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE disciplina (
        cod_disc TEXT PRIMARY KEY,
        nome TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE semestre (
        ano INTEGER NOT NULL,
        semestre INTEGER NOT NULL,
        PRIMARY KEY (ano, semestre)
    )
    """,
    """
    CREATE TABLE usuario (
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
    CREATE TABLE professor (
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
    CREATE TABLE turma (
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
    CREATE TABLE leciona (
        id_turma INTEGER NOT NULL REFERENCES turma(id_turma) ON DELETE CASCADE ON UPDATE CASCADE,
        mat_professor TEXT NOT NULL REFERENCES professor(mat_professor) ON DELETE CASCADE ON UPDATE CASCADE,
        PRIMARY KEY (id_turma, mat_professor)
    )
    """,
)


def _seed_sqlite_schema(pg: PostgresConnection) -> None:
    with pg.get_session() as session:
        for ddl in SQLITE_DDL:
            session.execute(text(ddl))
        session.execute(
            text("INSERT INTO departamento (cod_depto, nome) VALUES ('DCOMP', 'Computação')")
        )
        session.execute(
            text("INSERT INTO disciplina (cod_disc, nome) VALUES ('COMP0311', 'Banco de Dados')")
        )
        session.execute(
            text("INSERT INTO semestre (ano, semestre) VALUES (2026, 1)")
        )


class TestModelsSQL(unittest.TestCase):
    def test_usuario_validation_and_normalization(self) -> None:
        user = UsuarioCreate(
            cpf="111.111.111-00",
            nome="  Prof A  ",
            data_nascimento=date(1980, 3, 5),
            email='["profA@email.com", "alt@email.com"]',
            telefone="{99998888, 88889999}",
            login=" profa ",
            senha="123",
        )
        self.assertEqual(user.cpf, "11111111100")
        self.assertEqual(user.nome, "Prof A")
        self.assertEqual(user.email, ["profA@email.com", "alt@email.com"])
        self.assertEqual(user.telefone, ["99998888", "88889999"])
        self.assertEqual(user.login, "profa")

        user_from_decimal = Usuario.model_validate(
            {"cpf": Decimal("11111111100"), "nome": "Maria"}
        )
        self.assertEqual(user_from_decimal.cpf, "11111111100")

        for bad_cpf in ("abc", "12345678901234", True, ""):
            with self.assertRaises(ValidationError):
                UsuarioCreate(cpf=bad_cpf, nome="Teste")  # type: ignore[arg-type]

        with self.assertRaises(ValidationError):
            UsuarioCreate(cpf="11111111100", nome="   ")

    def test_professor_enums_and_constraints(self) -> None:
        prof = ProfessorCreate(
            mat_professor=" P100 ",
            cpf=11111111100,
            departamento="DCOMP",
            formacao=TipoFormacao.DOUTORADO,
            tipo_jornada_trabalho=TipoJornada.DEDICACAO_EXCLUSIVA,
            salario=4500.0,
        )
        self.assertEqual(prof.mat_professor, "P100")
        self.assertEqual(prof.cpf, "11111111100")
        self.assertEqual(prof.formacao, TipoFormacao.DOUTORADO)
        self.assertEqual(prof.tipo_jornada_trabalho, TipoJornada.DEDICACAO_EXCLUSIVA)

        with self.assertRaises(ValidationError):
            ProfessorCreate(mat_professor="P12345678")  # > 7 chars

        with self.assertRaises(ValidationError):
            ProfessorCreate(mat_professor="P100", formacao="PosDoc")  # type: ignore[arg-type]

        with self.assertRaises(ValidationError):
            ProfessorCreate(mat_professor="P100", salario=-10.0)

    def test_turma_and_leciona_models(self) -> None:
        turma_create = TurmaCreate(cod_disc="COMP0311", numero=1, ano=2026, semestre=1)
        self.assertIsNone(turma_create.id_turma)

        turma = Turma(id_turma=10, cod_disc="COMP0311", numero=1, ano=2026, semestre=1)
        self.assertEqual(turma.id_turma, 10)

        leciona = LecionaCreate(id_turma=10, mat_professor="P100")
        self.assertEqual(leciona.id_turma, 10)
        self.assertEqual(leciona.mat_professor, "P100")


class TestSQLRepositories(unittest.TestCase):
    def setUp(self) -> None:
        cfg = Config(use_local_fallback=True, sqlite_in_memory=True)
        self.pg = PostgresConnection(cfg)
        _seed_sqlite_schema(self.pg)
        self.usuario_repo = UsuarioRepository(self.pg)
        self.professor_repo = ProfessorRepository(self.pg)
        self.turma_repo = TurmaRepository(self.pg)
        self.leciona_repo = LecionaRepository(self.pg)

    def tearDown(self) -> None:
        self.pg.close()

    def test_usuario_crud(self) -> None:
        created = self.usuario_repo.create(
            UsuarioCreate(
                cpf="111.111.111-00",
                nome="Prof A",
                data_nascimento=date(1980, 3, 5),
                email=["profa@ufs.br"],
                telefone=["79999990000"],
                login="profa",
                senha="secret",
            )
        )
        self.assertIsInstance(created, Usuario)
        self.assertEqual(created.cpf, "11111111100")
        self.assertEqual(created.email, ["profa@ufs.br"])

        self.usuario_repo.create(
            UsuarioCreate(cpf="22222222200", nome="Prof B", login="profb")
        )
        all_users = self.usuario_repo.list_all()
        self.assertEqual([u.cpf for u in all_users], ["11111111100", "22222222200"])
        self.assertEqual(
            [u.cpf for u in self.usuario_repo.list_all(limit=1, offset=1)],
            ["22222222200"],
        )

        fetched = self.usuario_repo.get_by_id("111.111.111-00")
        self.assertIsNotNone(fetched)
        assert fetched is not None
        self.assertEqual(fetched.nome, "Prof A")
        self.assertIsNone(self.usuario_repo.get_by_id("99999999999"))

        updated = self.usuario_repo.update(
            "11111111100",
            UsuarioUpdate(nome="Prof A Atualizado", data_nascimento=None),
        )
        self.assertIsNotNone(updated)
        assert updated is not None
        self.assertEqual(updated.nome, "Prof A Atualizado")
        self.assertIsNone(updated.data_nascimento)
        self.assertEqual(updated.login, "profa")  # campo não enviado preservado

        # Update sem campos alterados retorna registro atual sem erro
        unchanged = self.usuario_repo.update("11111111100", UsuarioUpdate())
        self.assertEqual(unchanged, updated)
        self.assertIsNone(
            self.usuario_repo.update("99999999999", UsuarioUpdate(nome="Ninguém"))
        )

        deleted = self.usuario_repo.delete("11111111100")
        self.assertIsNotNone(deleted)
        assert deleted is not None
        self.assertEqual(deleted.cpf, "11111111100")
        self.assertIsNone(self.usuario_repo.get_by_id("11111111100"))
        self.assertIsNone(self.usuario_repo.delete("11111111100"))

    def test_professor_crud(self) -> None:
        self.usuario_repo.create(UsuarioCreate(cpf="11111111100", nome="Prof A"))
        created = self.professor_repo.create(
            ProfessorCreate(
                mat_professor="P100",
                cpf="11111111100",
                departamento="DCOMP",
                formacao=TipoFormacao.MESTRADO,
                data_admissao=date(2021, 5, 10),
                tipo_jornada_trabalho=TipoJornada.QUARENTA_HORAS,
                salario=3500.0,
            )
        )
        self.assertIsInstance(created, Professor)
        self.assertEqual(created.mat_professor, "P100")
        self.assertEqual(created.formacao, TipoFormacao.MESTRADO)

        self.assertEqual(len(self.professor_repo.list_all()), 1)
        self.assertIsNotNone(self.professor_repo.get_by_id("P100"))
        self.assertIsNone(self.professor_repo.get_by_id("P999"))

        updated = self.professor_repo.update(
            "P100",
            ProfessorUpdate(
                formacao=TipoFormacao.DOUTORADO,
                tipo_jornada_trabalho=TipoJornada.DEDICACAO_EXCLUSIVA,
                salario=6200.5,
            ),
        )
        self.assertIsNotNone(updated)
        assert updated is not None
        self.assertEqual(updated.formacao, TipoFormacao.DOUTORADO)
        self.assertEqual(updated.tipo_jornada_trabalho, TipoJornada.DEDICACAO_EXCLUSIVA)
        self.assertEqual(updated.salario, 6200.5)
        self.assertEqual(updated.departamento, "DCOMP")

        deleted = self.professor_repo.delete("P100")
        self.assertIsNotNone(deleted)
        assert deleted is not None
        self.assertEqual(deleted.mat_professor, "P100")
        self.assertEqual(self.professor_repo.list_all(), [])

    def test_turma_crud_with_generated_and_explicit_id(self) -> None:
        t1 = self.turma_repo.create(
            TurmaCreate(cod_disc="COMP0311", numero=1, ano=2026, semestre=1)
        )
        self.assertIsInstance(t1, Turma)
        self.assertGreaterEqual(t1.id_turma, 1)

        t2 = self.turma_repo.create(
            TurmaCreate(id_turma=50, cod_disc="COMP0311", numero=2, ano=2026, semestre=1)
        )
        self.assertEqual(t2.id_turma, 50)

        self.assertEqual([t.id_turma for t in self.turma_repo.list_all()], [t1.id_turma, 50])
        self.assertEqual(self.turma_repo.get_by_id(50), t2)

        updated = self.turma_repo.update(t1.id_turma, TurmaUpdate(numero=3))
        self.assertIsNotNone(updated)
        assert updated is not None
        self.assertEqual(updated.numero, 3)

        deleted = self.turma_repo.delete(t1.id_turma)
        self.assertIsNotNone(deleted)
        assert deleted is not None
        self.assertEqual(deleted.numero, 3)
        self.assertIsNone(self.turma_repo.get_by_id(t1.id_turma))

    def test_leciona_crud_composite_pk(self) -> None:
        self.usuario_repo.create(UsuarioCreate(cpf="11111111100", nome="Prof A"))
        self.usuario_repo.create(UsuarioCreate(cpf="11111111101", nome="Prof B"))
        self.professor_repo.create(ProfessorCreate(mat_professor="P100", cpf="11111111100"))
        self.professor_repo.create(ProfessorCreate(mat_professor="P200", cpf="11111111101"))
        turma = self.turma_repo.create(
            TurmaCreate(cod_disc="COMP0311", numero=1, ano=2026, semestre=1)
        )

        created = self.leciona_repo.create(
            LecionaCreate(id_turma=turma.id_turma, mat_professor="P100")
        )
        self.assertIsInstance(created, Leciona)
        self.assertEqual(created.id_turma, turma.id_turma)
        self.assertEqual(created.mat_professor, "P100")

        self.assertEqual(len(self.leciona_repo.list_all()), 1)
        self.assertEqual(
            self.leciona_repo.get_by_id((turma.id_turma, "P100")),
            created,
        )
        self.assertEqual(
            self.leciona_repo.get_by_id(turma.id_turma, "P100"),
            created,
        )

        updated = self.leciona_repo.update(
            turma.id_turma,
            "P100",
            LecionaUpdate(mat_professor="P200"),
        )
        self.assertIsNotNone(updated)
        assert updated is not None
        self.assertEqual(updated.mat_professor, "P200")
        self.assertIsNone(self.leciona_repo.get_by_id((turma.id_turma, "P100")))
        self.assertEqual(
            self.leciona_repo.get_by_id((turma.id_turma, "P200")),
            updated,
        )

        deleted = self.leciona_repo.delete((turma.id_turma, "P200"))
        self.assertEqual(deleted, updated)
        self.assertEqual(self.leciona_repo.list_all(), [])

    def test_parameterized_queries_prevent_sql_injection_and_support_shared_session(self) -> None:
        injection_name = "Robert'); DROP TABLE usuario; --"
        created = self.usuario_repo.create(
            UsuarioCreate(cpf="33333333300", nome=injection_name)
        )
        self.assertEqual(created.nome, injection_name)
        self.assertIsNone(self.professor_repo.get_by_id("P100' OR '1'='1"))
        self.assertEqual(len(self.usuario_repo.list_all()), 1)

        # Sessão compartilhada com rollback explícito não persiste alterações parciais
        with self.pg.get_session() as session:
            self.usuario_repo.create(
                UsuarioCreate(cpf="44444444400", nome="Rollback"),
                session=session,
            )
            session.rollback()
        self.assertIsNone(self.usuario_repo.get_by_id("44444444400"))


if __name__ == "__main__":
    unittest.main()
