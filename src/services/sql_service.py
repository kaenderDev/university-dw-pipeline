"""Camada de serviço para orquestração dos repositórios SQL da Parte 1."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from src.domain.models_sql import (
    Leciona,
    LecionaCreate,
    LecionaUpdate,
    Professor,
    ProfessorCreate,
    ProfessorUpdate,
    Turma,
    TurmaCreate,
    TurmaUpdate,
    Usuario,
    UsuarioCreate,
    UsuarioUpdate,
    normalize_cpf,
)
from src.infrastructure.postgres_connection import PostgresConnection
from src.repositories.sql import (
    LecionaRepository,
    ProfessorRepository,
    TurmaRepository,
    UsuarioRepository,
)


class SQLServiceError(Exception):
    """Exceção base da camada de serviço SQL."""


class EntityNotFoundError(SQLServiceError):
    """Lançada quando a entidade solicitada ou referenciada não existe."""


class SQLIntegrityError(SQLServiceError):
    """Lançada em violações de unicidade, chave estrangeira ou domínio no banco."""


class SQLService:
    """Orquestra CRUD, validações cruzadas e transações das 4 entidades da Parte 1."""

    def __init__(
        self,
        connection: PostgresConnection,
        *,
        usuario_repo: UsuarioRepository | None = None,
        professor_repo: ProfessorRepository | None = None,
        turma_repo: TurmaRepository | None = None,
        leciona_repo: LecionaRepository | None = None,
    ) -> None:
        self.connection = connection
        self.usuario_repo = usuario_repo or UsuarioRepository(connection)
        self.professor_repo = professor_repo or ProfessorRepository(connection)
        self.turma_repo = turma_repo or TurmaRepository(connection)
        self.leciona_repo = leciona_repo or LecionaRepository(connection)

    @contextmanager
    def transaction(self, session: Session | None = None) -> Iterator[Session]:
        """Abre uma transação gerenciada ou reutiliza a sessão informada."""
        if session is not None:
            yield session
            return
        with self.connection.get_session() as owned_session:
            yield owned_session

    @contextmanager
    def _handle_db_errors(self, action: str) -> Iterator[None]:
        """Traduz exceções SQLAlchemy em exceções de domínio do serviço."""
        try:
            yield
        except IntegrityError as exc:
            raise SQLIntegrityError(f"Violação de integridade ao {action}: {exc}") from exc
        except SQLAlchemyError as exc:
            raise SQLServiceError(f"Erro ao {action}: {exc}") from exc

    def _qualified_table(self, session: Session, table_name: str) -> str:
        if session.get_bind().dialect.name == "sqlite":
            return table_name
        return f"universidade.{table_name}"

    def _reference_exists(
        self,
        session: Session,
        table_name: str,
        filters: dict[str, Any],
    ) -> bool:
        """Verifica existência de registro referenciado usando query parametrizada."""
        table_ref = self._qualified_table(session, table_name)
        where_sql = " AND ".join(f"{col} = :{col}" for col in filters)
        stmt = text(f"SELECT 1 FROM {table_ref} WHERE {where_sql} LIMIT 1")
        return session.execute(stmt, filters).first() is not None

    def _ensure_departamento_exists(self, session: Session, cod_depto: str | None) -> None:
        if cod_depto is not None and not self._reference_exists(
            session, "departamento", {"cod_depto": cod_depto}
        ):
            raise EntityNotFoundError(f"Departamento '{cod_depto}' não encontrado.")

    def _ensure_disciplina_exists(self, session: Session, cod_disc: str) -> None:
        if not self._reference_exists(session, "disciplina", {"cod_disc": cod_disc}):
            raise EntityNotFoundError(f"Disciplina '{cod_disc}' não encontrada.")

    def _ensure_semestre_exists(
        self,
        session: Session,
        ano: int | None,
        semestre: int | None,
    ) -> None:
        if ano is not None and semestre is not None:
            if not self._reference_exists(
                session, "semestre", {"ano": ano, "semestre": semestre}
            ):
                raise EntityNotFoundError(f"Semestre {ano}.{semestre} não encontrado.")

    def _ensure_usuario_exists(self, session: Session, cpf: str | int | None) -> None:
        if cpf is not None and self.usuario_repo.get_by_id(cpf, session=session) is None:
            raise EntityNotFoundError(
                f"Usuário com CPF '{normalize_cpf(cpf)}' não encontrado."
            )

    def _ensure_turma_exists(self, session: Session, id_turma: int) -> Turma:
        turma = self.turma_repo.get_by_id(id_turma, session=session)
        if turma is None:
            raise EntityNotFoundError(f"Turma {id_turma} não encontrada.")
        return turma

    def _ensure_professor_exists(self, session: Session, mat_professor: str) -> Professor:
        professor = self.professor_repo.get_by_id(mat_professor, session=session)
        if professor is None:
            raise EntityNotFoundError(f"Professor '{mat_professor}' não encontrado.")
        return professor

    # -------------------------------------------------------------------------
    # Usuário
    # -------------------------------------------------------------------------

    def create_usuario(
        self,
        data: UsuarioCreate,
        *,
        session: Session | None = None,
    ) -> Usuario:
        """Cria um novo usuário após validar duplicidade de chave."""
        with self._handle_db_errors("criar usuário"):
            with self.transaction(session) as active_session:
                if self.usuario_repo.get_by_id(data.cpf, session=active_session) is not None:
                    raise SQLIntegrityError(f"Já existe usuário com CPF '{data.cpf}'.")
                return self.usuario_repo.create(data, session=active_session)

    def list_usuarios(
        self,
        *,
        limit: int | None = None,
        offset: int = 0,
        session: Session | None = None,
    ) -> list[Usuario]:
        """Lista os usuários cadastrados."""
        return self.usuario_repo.list_all(limit=limit, offset=offset, session=session)

    def get_usuario(
        self,
        cpf: str | int,
        *,
        session: Session | None = None,
    ) -> Usuario | None:
        """Busca um usuário pelo CPF."""
        return self.usuario_repo.get_by_id(cpf, session=session)

    def update_usuario(
        self,
        cpf: str | int,
        data: UsuarioUpdate,
        *,
        session: Session | None = None,
    ) -> Usuario:
        """Atualiza um usuário existente ou lança EntityNotFoundError."""
        with self._handle_db_errors("atualizar usuário"):
            with self.transaction(session) as active_session:
                updated = self.usuario_repo.update(cpf, data, session=active_session)
                if updated is None:
                    raise EntityNotFoundError(
                        f"Usuário com CPF '{normalize_cpf(cpf)}' não encontrado."
                    )
                return updated

    def delete_usuario(
        self,
        cpf: str | int,
        *,
        session: Session | None = None,
    ) -> Usuario:
        """Remove um usuário pelo CPF ou lança EntityNotFoundError."""
        with self._handle_db_errors("remover usuário"):
            with self.transaction(session) as active_session:
                deleted = self.usuario_repo.delete(cpf, session=active_session)
                if deleted is None:
                    raise EntityNotFoundError(
                        f"Usuário com CPF '{normalize_cpf(cpf)}' não encontrado."
                    )
                return deleted

    # -------------------------------------------------------------------------
    # Professor
    # -------------------------------------------------------------------------

    def create_professor(
        self,
        data: ProfessorCreate,
        *,
        session: Session | None = None,
    ) -> Professor:
        """Cria um professor validando referências para Usuário e Departamento."""
        with self._handle_db_errors("criar professor"):
            with self.transaction(session) as active_session:
                if (
                    self.professor_repo.get_by_id(data.mat_professor, session=active_session)
                    is not None
                ):
                    raise SQLIntegrityError(
                        f"Já existe professor com matrícula '{data.mat_professor}'."
                    )
                self._ensure_usuario_exists(active_session, data.cpf)
                self._ensure_departamento_exists(active_session, data.departamento)
                return self.professor_repo.create(data, session=active_session)

    def list_professores(
        self,
        *,
        limit: int | None = None,
        offset: int = 0,
        session: Session | None = None,
    ) -> list[Professor]:
        """Lista os professores cadastrados."""
        return self.professor_repo.list_all(limit=limit, offset=offset, session=session)

    def get_professor(
        self,
        mat_professor: str,
        *,
        session: Session | None = None,
    ) -> Professor | None:
        """Busca um professor pela matrícula."""
        return self.professor_repo.get_by_id(mat_professor, session=session)

    def update_professor(
        self,
        mat_professor: str,
        data: ProfessorUpdate,
        *,
        session: Session | None = None,
    ) -> Professor:
        """Atualiza dados de um professor validando novas referências."""
        changes = data.model_dump(exclude_unset=True)
        with self._handle_db_errors("atualizar professor"):
            with self.transaction(session) as active_session:
                self._ensure_professor_exists(active_session, mat_professor)
                if "cpf" in changes:
                    self._ensure_usuario_exists(active_session, changes["cpf"])
                if "departamento" in changes:
                    self._ensure_departamento_exists(active_session, changes["departamento"])
                updated = self.professor_repo.update(
                    mat_professor, data, session=active_session
                )
                assert updated is not None
                return updated

    def delete_professor(
        self,
        mat_professor: str,
        *,
        session: Session | None = None,
    ) -> Professor:
        """Remove um professor pela matrícula ou lança EntityNotFoundError."""
        with self._handle_db_errors("remover professor"):
            with self.transaction(session) as active_session:
                deleted = self.professor_repo.delete(mat_professor, session=active_session)
                if deleted is None:
                    raise EntityNotFoundError(f"Professor '{mat_professor}' não encontrado.")
                return deleted

    # -------------------------------------------------------------------------
    # Turma
    # -------------------------------------------------------------------------

    def create_turma(
        self,
        data: TurmaCreate,
        *,
        session: Session | None = None,
    ) -> Turma:
        """Cria uma turma validando disciplina e semestre referenciados."""
        with self._handle_db_errors("criar turma"):
            with self.transaction(session) as active_session:
                if (
                    data.id_turma is not None
                    and self.turma_repo.get_by_id(data.id_turma, session=active_session)
                    is not None
                ):
                    raise SQLIntegrityError(f"Já existe turma com id {data.id_turma}.")
                self._ensure_disciplina_exists(active_session, data.cod_disc)
                self._ensure_semestre_exists(active_session, data.ano, data.semestre)
                return self.turma_repo.create(data, session=active_session)

    def list_turmas(
        self,
        *,
        limit: int | None = None,
        offset: int = 0,
        session: Session | None = None,
    ) -> list[Turma]:
        """Lista as turmas cadastradas."""
        return self.turma_repo.list_all(limit=limit, offset=offset, session=session)

    def get_turma(
        self,
        id_turma: int,
        *,
        session: Session | None = None,
    ) -> Turma | None:
        """Busca uma turma pelo ID."""
        return self.turma_repo.get_by_id(id_turma, session=session)

    def update_turma(
        self,
        id_turma: int,
        data: TurmaUpdate,
        *,
        session: Session | None = None,
    ) -> Turma:
        """Atualiza uma turma existente validando disciplina e semestre."""
        changes = data.model_dump(exclude_unset=True)
        with self._handle_db_errors("atualizar turma"):
            with self.transaction(session) as active_session:
                current = self._ensure_turma_exists(active_session, id_turma)
                if "cod_disc" in changes and changes["cod_disc"] is not None:
                    self._ensure_disciplina_exists(active_session, changes["cod_disc"])
                effective_ano = changes.get("ano", current.ano)
                effective_semestre = changes.get("semestre", current.semestre)
                self._ensure_semestre_exists(
                    active_session, effective_ano, effective_semestre
                )
                updated = self.turma_repo.update(id_turma, data, session=active_session)
                assert updated is not None
                return updated

    def delete_turma(
        self,
        id_turma: int,
        *,
        session: Session | None = None,
    ) -> Turma:
        """Remove uma turma pelo ID ou lança EntityNotFoundError."""
        with self._handle_db_errors("remover turma"):
            with self.transaction(session) as active_session:
                deleted = self.turma_repo.delete(id_turma, session=active_session)
                if deleted is None:
                    raise EntityNotFoundError(f"Turma {id_turma} não encontrada.")
                return deleted

    # -------------------------------------------------------------------------
    # Leciona
    # -------------------------------------------------------------------------

    def create_leciona(
        self,
        data: LecionaCreate,
        *,
        session: Session | None = None,
    ) -> Leciona:
        """Associa um professor a uma turma validando ambas as referências."""
        with self._handle_db_errors("criar vínculo leciona"):
            with self.transaction(session) as active_session:
                self._ensure_turma_exists(active_session, data.id_turma)
                self._ensure_professor_exists(active_session, data.mat_professor)
                if (
                    self.leciona_repo.get_by_id(
                        data.id_turma, data.mat_professor, session=active_session
                    )
                    is not None
                ):
                    raise SQLIntegrityError(
                        f"Vínculo Leciona ({data.id_turma}, '{data.mat_professor}') já existe."
                    )
                return self.leciona_repo.create(data, session=active_session)

    def list_leciona(
        self,
        *,
        limit: int | None = None,
        offset: int = 0,
        session: Session | None = None,
    ) -> list[Leciona]:
        """Lista os vínculos de leciona cadastrados."""
        return self.leciona_repo.list_all(limit=limit, offset=offset, session=session)

    def get_leciona(
        self,
        id_turma: int,
        mat_professor: str,
        *,
        session: Session | None = None,
    ) -> Leciona | None:
        """Busca um vínculo leciona pela chave composta."""
        return self.leciona_repo.get_by_id(id_turma, mat_professor, session=session)

    def update_leciona(
        self,
        id_turma: int,
        mat_professor: str,
        data: LecionaUpdate,
        *,
        session: Session | None = None,
    ) -> Leciona:
        """Atualiza um vínculo leciona existente validando novas referências."""
        changes = data.model_dump(exclude_unset=True)
        with self._handle_db_errors("atualizar vínculo leciona"):
            with self.transaction(session) as active_session:
                current = self.leciona_repo.get_by_id(
                    id_turma, mat_professor, session=active_session
                )
                if current is None:
                    raise EntityNotFoundError(
                        f"Vínculo Leciona ({id_turma}, '{mat_professor}') não encontrado."
                    )
                target_turma = changes.get("id_turma", current.id_turma)
                target_prof = changes.get("mat_professor", current.mat_professor)
                if target_turma is None or target_prof is None:
                    raise SQLIntegrityError(
                        "id_turma e mat_professor não podem ser nulos em leciona."
                    )
                if "id_turma" in changes:
                    self._ensure_turma_exists(active_session, target_turma)
                if "mat_professor" in changes:
                    self._ensure_professor_exists(active_session, target_prof)
                if (target_turma, target_prof) != (id_turma, mat_professor):
                    if (
                        self.leciona_repo.get_by_id(
                            target_turma, target_prof, session=active_session
                        )
                        is not None
                    ):
                        raise SQLIntegrityError(
                            f"Vínculo Leciona ({target_turma}, '{target_prof}') já existe."
                        )
                updated = self.leciona_repo.update(
                    id_turma, mat_professor, data, session=active_session
                )
                assert updated is not None
                return updated

    def delete_leciona(
        self,
        id_turma: int,
        mat_professor: str,
        *,
        session: Session | None = None,
    ) -> Leciona:
        """Remove um vínculo leciona ou lança EntityNotFoundError."""
        with self._handle_db_errors("remover vínculo leciona"):
            with self.transaction(session) as active_session:
                deleted = self.leciona_repo.delete(
                    id_turma, mat_professor, session=active_session
                )
                if deleted is None:
                    raise EntityNotFoundError(
                        f"Vínculo Leciona ({id_turma}, '{mat_professor}') não encontrado."
                    )
                return deleted

    # -------------------------------------------------------------------------
    # Orquestrações Transacionais Compostas
    # -------------------------------------------------------------------------

    def criar_professor_com_usuario(
        self,
        usuario_data: UsuarioCreate,
        professor_data: ProfessorCreate,
        *,
        session: Session | None = None,
    ) -> tuple[Usuario, Professor]:
        """Cria Usuário e Professor na mesma transação atômica (com rollback automático)."""
        if professor_data.cpf is not None and professor_data.cpf != usuario_data.cpf:
            raise SQLIntegrityError(
                "CPF do professor difere do CPF informado para o usuário."
            )
        professor_payload = (
            professor_data
            if professor_data.cpf is not None
            else professor_data.model_copy(update={"cpf": usuario_data.cpf})
        )
        with self.transaction(session) as active_session:
            usuario = self.create_usuario(usuario_data, session=active_session)
            professor = self.create_professor(professor_payload, session=active_session)
            return usuario, professor

    def criar_turma_com_professor(
        self,
        turma_data: TurmaCreate,
        mat_professor: str,
        *,
        session: Session | None = None,
    ) -> tuple[Turma, Leciona]:
        """Cria uma Turma e associa um Professor em Leciona na mesma transação."""
        with self.transaction(session) as active_session:
            turma = self.create_turma(turma_data, session=active_session)
            leciona = self.create_leciona(
                LecionaCreate(id_turma=turma.id_turma, mat_professor=mat_professor),
                session=active_session,
            )
            return turma, leciona
