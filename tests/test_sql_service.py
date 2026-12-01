"""Suíte unittest para SQLService e ciclo completo de CRUD da Parte 1."""

from __future__ import annotations

import unittest
from datetime import date

from sqlalchemy import text

from src.domain.models_sql import (
    LecionaCreate,
    LecionaUpdate,
    ProfessorCreate,
    ProfessorUpdate,
    TipoFormacao,
    TipoJornada,
    TurmaCreate,
    TurmaUpdate,
    UsuarioCreate,
    UsuarioUpdate,
)
from src.infrastructure import Config, PostgresConnection
from src.services import (
    EntityNotFoundError,
    SQLIntegrityError,
    SQLService,
)

SERVICE_TEST_DDL = (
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


class TestSQLServiceFullCRUD(unittest.TestCase):
    def setUp(self) -> None:
        cfg = Config(use_local_fallback=True, sqlite_in_memory=True)
        self.pg = PostgresConnection(cfg)
        with self.pg.get_session() as session:
            for ddl in SERVICE_TEST_DDL:
                session.execute(text(ddl))
            session.execute(
                text(
                    "INSERT INTO departamento (cod_depto, nome) "
                    "VALUES ('DCOMP', 'Computação'), ('DMA', 'Matemática')"
                )
            )
            session.execute(
                text(
                    "INSERT INTO disciplina (cod_disc, nome) "
                    "VALUES ('COMP0311', 'Banco de Dados'), ('MAT0064', 'Cálculo I')"
                )
            )
            session.execute(
                text(
                    "INSERT INTO semestre (ano, semestre) "
                    "VALUES (2026, 1), (2026, 2)"
                )
            )
        self.service = SQLService(self.pg)

    def tearDown(self) -> None:
        self.pg.close()

    def test_full_end_to_end_crud_lifecycle_for_all_four_entities(self) -> None:
        # 1. CREATE Usuário + Professor atomicamente
        usuario, professor = self.service.criar_professor_com_usuario(
            UsuarioCreate(
                cpf="111.111.111-00",
                nome="Prof A",
                data_nascimento=date(1980, 3, 5),
                email=["profa@ufs.br"],
                telefone=["79999990000"],
                login="profa",
                senha="secret",
            ),
            ProfessorCreate(
                mat_professor="P100",
                departamento="DCOMP",
                formacao=TipoFormacao.MESTRADO,
                data_admissao=date(2020, 2, 1),
                tipo_jornada_trabalho=TipoJornada.QUARENTA_HORAS,
                salario=4000.0,
            ),
        )
        self.assertEqual(usuario.cpf, "11111111100")
        self.assertEqual(professor.cpf, "11111111100")
        self.assertEqual(professor.mat_professor, "P100")

        # 2. CREATE Turma + Leciona atomicamente
        turma, leciona = self.service.criar_turma_com_professor(
            TurmaCreate(cod_disc="COMP0311", numero=1, ano=2026, semestre=1),
            mat_professor="P100",
        )
        self.assertGreaterEqual(turma.id_turma, 1)
        self.assertEqual(leciona.id_turma, turma.id_turma)
        self.assertEqual(leciona.mat_professor, "P100")

        # 3. READ (list & get) das 4 entidades
        self.assertEqual(len(self.service.list_usuarios()), 1)
        self.assertEqual(len(self.service.list_professores()), 1)
        self.assertEqual(len(self.service.list_turmas()), 1)
        self.assertEqual(len(self.service.list_leciona()), 1)
        self.assertIsNotNone(self.service.get_usuario("11111111100"))
        self.assertIsNotNone(self.service.get_professor("P100"))
        self.assertIsNotNone(self.service.get_turma(turma.id_turma))
        self.assertIsNotNone(self.service.get_leciona(turma.id_turma, "P100"))

        # 4. UPDATE das 4 entidades
        updated_user = self.service.update_usuario(
            "11111111100",
            UsuarioUpdate(nome="Prof A Doutor", email=["profa@dcomp.ufs.br"]),
        )
        self.assertEqual(updated_user.nome, "Prof A Doutor")
        self.assertEqual(updated_user.email, ["profa@dcomp.ufs.br"])

        updated_prof = self.service.update_professor(
            "P100",
            ProfessorUpdate(
                departamento="DMA",
                formacao=TipoFormacao.DOUTORADO,
                tipo_jornada_trabalho=TipoJornada.DEDICACAO_EXCLUSIVA,
                salario=6500.0,
            ),
        )
        self.assertEqual(updated_prof.departamento, "DMA")
        self.assertEqual(updated_prof.formacao, TipoFormacao.DOUTORADO)
        self.assertEqual(updated_prof.salario, 6500.0)

        updated_turma = self.service.update_turma(
            turma.id_turma,
            TurmaUpdate(cod_disc="MAT0064", numero=2, semestre=2),
        )
        self.assertEqual(updated_turma.cod_disc, "MAT0064")
        self.assertEqual(updated_turma.numero, 2)
        self.assertEqual(updated_turma.semestre, 2)

        # Cria segundo professor para testar atualização de Leciona
        self.service.create_usuario(UsuarioCreate(cpf="22222222200", nome="Prof B"))
        self.service.create_professor(
            ProfessorCreate(mat_professor="P200", cpf="22222222200", departamento="DMA")
        )
        updated_leciona = self.service.update_leciona(
            turma.id_turma,
            "P100",
            LecionaUpdate(mat_professor="P200"),
        )
        self.assertEqual(updated_leciona.mat_professor, "P200")
        self.assertIsNone(self.service.get_leciona(turma.id_turma, "P100"))

        # 5. DELETE das 4 entidades
        deleted_leciona = self.service.delete_leciona(turma.id_turma, "P200")
        self.assertEqual(deleted_leciona.mat_professor, "P200")
        self.assertEqual(self.service.list_leciona(), [])

        deleted_turma = self.service.delete_turma(turma.id_turma)
        self.assertEqual(deleted_turma.id_turma, turma.id_turma)
        self.assertIsNone(self.service.get_turma(turma.id_turma))

        deleted_prof = self.service.delete_professor("P100")
        self.assertEqual(deleted_prof.mat_professor, "P100")
        self.assertIsNone(self.service.get_professor("P100"))

        deleted_user = self.service.delete_usuario("11111111100")
        self.assertEqual(deleted_user.cpf, "11111111100")
        self.assertIsNone(self.service.get_usuario("11111111100"))

    def test_cross_entity_validation_and_not_found_errors(self) -> None:
        self.service.create_usuario(
            UsuarioCreate(cpf="11111111100", nome="Prof A", login="profa")
        )

        # Duplicidade de PK ou UNIQUE login gera SQLIntegrityError
        with self.assertRaises(SQLIntegrityError):
            self.service.create_usuario(UsuarioCreate(cpf="11111111100", nome="Dup"))
        with self.assertRaises(SQLIntegrityError):
            self.service.create_usuario(
                UsuarioCreate(cpf="99999999900", nome="Dup Login", login="profa")
            )

        # Referências inexistentes geram EntityNotFoundError
        with self.assertRaises(EntityNotFoundError):
            self.service.create_professor(
                ProfessorCreate(mat_professor="P100", cpf="88888888800")
            )
        with self.assertRaises(EntityNotFoundError):
            self.service.create_professor(
                ProfessorCreate(
                    mat_professor="P100", cpf="11111111100", departamento="INEX"
                )
            )
        with self.assertRaises(EntityNotFoundError):
            self.service.create_turma(TurmaCreate(cod_disc="NAOEX"))
        with self.assertRaises(EntityNotFoundError):
            self.service.create_turma(
                TurmaCreate(cod_disc="COMP0311", ano=2030, semestre=1)
            )

        # Update / Delete em registros inexistentes
        with self.assertRaises(EntityNotFoundError):
            self.service.update_usuario("88888888800", UsuarioUpdate(nome="X"))
        with self.assertRaises(EntityNotFoundError):
            self.service.delete_usuario("88888888800")
        with self.assertRaises(EntityNotFoundError):
            self.service.update_professor("P999", ProfessorUpdate(salario=100.0))
        with self.assertRaises(EntityNotFoundError):
            self.service.delete_professor("P999")
        with self.assertRaises(EntityNotFoundError):
            self.service.update_turma(9999, TurmaUpdate(numero=1))
        with self.assertRaises(EntityNotFoundError):
            self.service.delete_turma(9999)
        with self.assertRaises(EntityNotFoundError):
            self.service.create_leciona(LecionaCreate(id_turma=9999, mat_professor="P100"))
        with self.assertRaises(EntityNotFoundError):
            self.service.update_leciona(9999, "P100", LecionaUpdate(mat_professor="P200"))
        with self.assertRaises(EntityNotFoundError):
            self.service.delete_leciona(9999, "P100")

    def test_atomic_rollback_on_composite_operations(self) -> None:
        # Se departamento não existir ao criar professor + usuário, o usuário também sofre rollback
        with self.assertRaises(EntityNotFoundError):
            self.service.criar_professor_com_usuario(
                UsuarioCreate(cpf="55555555500", nome="Rollback User"),
                ProfessorCreate(mat_professor="P555", departamento="INEX"),
            )
        self.assertIsNone(self.service.get_usuario("55555555500"))
        self.assertIsNone(self.service.get_professor("P555"))

        # Se professor não existir ao criar turma + professor, a turma também sofre rollback
        with self.assertRaises(EntityNotFoundError):
            self.service.criar_turma_com_professor(
                TurmaCreate(cod_disc="COMP0311", numero=10, ano=2026, semestre=1),
                mat_professor="PINEX",
            )
        self.assertEqual(self.service.list_turmas(), [])
        self.assertEqual(self.service.list_leciona(), [])

        # Conflito de CPF entre UsuarioCreate e ProfessorCreate
        with self.assertRaises(SQLIntegrityError):
            self.service.criar_professor_com_usuario(
                UsuarioCreate(cpf="66666666600", nome="Mismatch"),
                ProfessorCreate(mat_professor="P666", cpf="77777777700"),
            )
        self.assertIsNone(self.service.get_usuario("66666666600"))

    def test_leciona_duplicate_and_conflict_update(self) -> None:
        self.service.criar_professor_com_usuario(
            UsuarioCreate(cpf="11111111100", nome="Prof A"),
            ProfessorCreate(mat_professor="P100", departamento="DCOMP"),
        )
        self.service.criar_professor_com_usuario(
            UsuarioCreate(cpf="22222222200", nome="Prof B"),
            ProfessorCreate(mat_professor="P200", departamento="DCOMP"),
        )
        t1, _ = self.service.criar_turma_com_professor(
            TurmaCreate(cod_disc="COMP0311", numero=1, ano=2026, semestre=1),
            mat_professor="P100",
        )
        self.service.create_leciona(LecionaCreate(id_turma=t1.id_turma, mat_professor="P200"))

        with self.assertRaises(SQLIntegrityError):
            self.service.create_leciona(
                LecionaCreate(id_turma=t1.id_turma, mat_professor="P100")
            )

        with self.assertRaises(SQLIntegrityError):
            self.service.update_leciona(
                t1.id_turma,
                "P100",
                LecionaUpdate(mat_professor="P200"),
            )


if __name__ == "__main__":
    unittest.main()
