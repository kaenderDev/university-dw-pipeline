"""Camada de serviço para orquestração NoSQL (Parte 2) com integridade referencial e domínio."""

from __future__ import annotations

from datetime import date
from typing import Any

from src.domain.models_nosql import (
    CursoNoSQL,
    CursoNoSQLCreate,
    CursoNoSQLUpdate,
    EstudanteNoSQL,
    EstudanteNoSQLCreate,
    EstudanteNoSQLUpdate,
    UsuarioNoSQL,
    UsuarioNoSQLCreate,
    UsuarioNoSQLUpdate,
    VinculoNoSQL,
    VinculoNoSQLCreate,
    VinculoNoSQLUpdate,
)
from src.domain.models_sql import normalize_cpf
from src.infrastructure.mongo_connection import MongoConnection
from src.repositories.nosql import (
    CursoNoSQLRepository,
    EstudanteNoSQLRepository,
    RepositoryDuplicateError,
    RepositorySchemaError,
    UsuarioNoSQLRepository,
    VinculoNoSQLRepository,
    ensure_collections_and_indexes,
    get_constraints_summary,
)


class NoSQLServiceError(Exception):
    """Exceção base da camada de serviço NoSQL."""

    def __init__(
        self,
        message: str,
        *,
        field: str | None = None,
        constraint: str | None = None,
        suggestion: str | None = None,
    ) -> None:
        super().__init__(message)
        self.field = field
        self.constraint = constraint
        self.suggestion = suggestion


class NoSQLNotFoundError(NoSQLServiceError):
    """Lançada quando o documento solicitado ou referenciado não existe."""


class NoSQLIntegrityError(NoSQLServiceError):
    """Lançada em violações de chave única, FK cruzada ou ON DELETE RESTRICT."""


class NoSQLDomainError(NoSQLServiceError):
    """Lançada em violações de domínio, not null ou $jsonSchema."""


class NoSQLService:
    """Orquestra CRUD NoSQL garantindo as 3 camadas de restrições relacionais no MongoDB."""

    def __init__(
        self,
        connection: MongoConnection,
        *,
        usuario_repo: UsuarioNoSQLRepository | None = None,
        curso_repo: CursoNoSQLRepository | None = None,
        estudante_repo: EstudanteNoSQLRepository | None = None,
        vinculo_repo: VinculoNoSQLRepository | None = None,
    ) -> None:
        self.connection = connection
        self.usuario_repo = usuario_repo or UsuarioNoSQLRepository(connection)
        self.curso_repo = curso_repo or CursoNoSQLRepository(connection)
        self.estudante_repo = estudante_repo or EstudanteNoSQLRepository(connection)
        self.vinculo_repo = vinculo_repo or VinculoNoSQLRepository(connection)
        self.ensure_constraints()

    def ensure_constraints(self) -> None:
        """Garante criação dos validadores $jsonSchema e índices únicos."""
        db = self.connection.get_database()
        ensure_collections_and_indexes(db, is_mock=self.connection.is_local_fallback)

    def constraints_info(self) -> dict[str, Any]:
        """Retorna resumo das restrições ativas nas 3 camadas de defesa."""
        return get_constraints_summary()

    # -------------------------------------------------------------------------
    # Validações de Integridade Referencial (FKs)
    # -------------------------------------------------------------------------

    def _require_usuario_cpf(self, cpf: str) -> UsuarioNoSQL:
        normalized = normalize_cpf(cpf)
        usuario = self.usuario_repo.get_by_key(normalized)
        if usuario is None:
            raise NoSQLIntegrityError(
                f"Integridade referencial violada: Usuário com CPF '{normalized}' não existe na coleção 'usuarios'.",
                field="usuario_cpf",
                constraint="FK estudantes.usuario_cpf -> usuarios.cpf",
                suggestion="Cadastre primeiro o usuário na aba Usuários ou selecione um CPF já existente.",
            )
        return usuario

    def _require_estudante_matricula(self, matricula: str) -> EstudanteNoSQL:
        estudante = self.estudante_repo.get_by_key(matricula)
        if estudante is None:
            raise NoSQLIntegrityError(
                f"Integridade referencial violada: Estudante '{matricula}' não existe na coleção 'estudantes'.",
                field="estudante_matricula",
                constraint="FK vinculos.estudante_matricula -> estudantes.matricula",
                suggestion="Cadastre o estudante primeiro ou informe uma matrícula válida.",
            )
        return estudante

    def _require_curso_codigo(self, codigo: str) -> CursoNoSQL:
        curso = self.curso_repo.get_by_key(codigo)
        if curso is None:
            raise NoSQLIntegrityError(
                f"Integridade referencial violada: Curso '{codigo}' não existe na coleção 'cursos'.",
                field="curso_codigo",
                constraint="FK vinculos.curso_codigo -> cursos.codigo",
                suggestion="Cadastre o curso primeiro ou escolha um código de curso existente.",
            )
        return curso

    # -------------------------------------------------------------------------
    # Usuários
    # -------------------------------------------------------------------------

    def create_usuario(self, data: UsuarioNoSQLCreate) -> UsuarioNoSQL:
        if self.usuario_repo.get_by_key(data.cpf) is not None:
            raise NoSQLIntegrityError(
                f"Chave primária duplicada: já existe usuário com CPF '{data.cpf}'.",
                field="cpf",
                constraint="PK / Unique Index (uq_usuario_cpf)",
                suggestion="Informe outro CPF ou edite o usuário existente.",
            )
        if data.login and self.usuario_repo.find_one({"login": data.login}) is not None:
            raise NoSQLIntegrityError(
                f"Restrição de unicidade violada: o login '{data.login}' já está em uso.",
                field="login",
                constraint="Unique Index (uq_usuario_login)",
                suggestion="Escolha um login diferente.",
            )
        try:
            return self.usuario_repo.create(data)
        except RepositoryDuplicateError as exc:
            raise NoSQLIntegrityError(
                f"Violação de chave única ao criar usuário: {exc}",
                constraint="Unique Index MongoDB",
            ) from exc
        except RepositorySchemaError as exc:
            raise NoSQLDomainError(
                f"Documento rejeitado pelo $jsonSchema do MongoDB: {exc}",
                constraint="MongoDB $jsonSchema",
            ) from exc

    def list_usuarios(self, *, limit: int | None = None, offset: int = 0) -> list[UsuarioNoSQL]:
        return self.usuario_repo.list_all(limit=limit, offset=offset)

    def update_usuario(self, cpf: str, data: UsuarioNoSQLUpdate) -> UsuarioNoSQL:
        normalized = normalize_cpf(cpf)
        if self.usuario_repo.get_by_key(normalized) is None:
            raise NoSQLNotFoundError(f"Usuário com CPF '{normalized}' não encontrado.")
        changes = data.model_dump(exclude_unset=True)
        if changes.get("login"):
            other = self.usuario_repo.find_one({"login": changes["login"]})
            if other is not None and other.cpf != normalized:
                raise NoSQLIntegrityError(
                    f"Restrição de unicidade violada: o login '{changes['login']}' pertence a outro usuário.",
                    field="login",
                    constraint="Unique Index (uq_usuario_login)",
                )
        try:
            updated = self.usuario_repo.update(normalized, data)
            assert updated is not None
            return updated
        except RepositoryDuplicateError as exc:
            raise NoSQLIntegrityError(
                f"Violação de chave única ao atualizar usuário: {exc}",
                constraint="Unique Index MongoDB",
            ) from exc
        except RepositorySchemaError as exc:
            raise NoSQLDomainError(
                f"Atualização rejeitada pelo $jsonSchema do MongoDB: {exc}",
                constraint="MongoDB $jsonSchema",
            ) from exc

    def delete_usuario(self, cpf: str) -> UsuarioNoSQL:
        normalized = normalize_cpf(cpf)
        if self.usuario_repo.get_by_key(normalized) is None:
            raise NoSQLNotFoundError(f"Usuário com CPF '{normalized}' não encontrado.")
        dependent = self.estudante_repo.find_one({"usuario_cpf": normalized})
        if dependent is not None:
            raise NoSQLIntegrityError(
                f"Remoção bloqueada (RESTRICT): o usuário '{normalized}' está vinculado ao estudante '{dependent.matricula}'.",
                field="cpf",
                constraint="ON DELETE RESTRICT (estudantes.usuario_cpf -> usuarios.cpf)",
                suggestion=f"Remova antes o estudante '{dependent.matricula}' ou desvincule seu CPF.",
            )
        deleted = self.usuario_repo.delete(normalized)
        assert deleted is not None
        return deleted

    # -------------------------------------------------------------------------
    # Cursos
    # -------------------------------------------------------------------------

    def create_curso(self, data: CursoNoSQLCreate) -> CursoNoSQL:
        if self.curso_repo.get_by_key(data.codigo) is not None:
            raise NoSQLIntegrityError(
                f"Chave primária duplicada: já existe curso com código '{data.codigo}'.",
                field="codigo",
                constraint="PK / Unique Index (uq_curso_codigo)",
                suggestion="Informe outro código de curso.",
            )
        try:
            return self.curso_repo.create(data)
        except RepositoryDuplicateError as exc:
            raise NoSQLIntegrityError(
                f"Violação de chave única ao criar curso: {exc}",
                constraint="Unique Index MongoDB",
            ) from exc
        except RepositorySchemaError as exc:
            raise NoSQLDomainError(
                f"Documento rejeitado pelo $jsonSchema do MongoDB: {exc}",
                constraint="MongoDB $jsonSchema",
            ) from exc

    def list_cursos(self, *, limit: int | None = None, offset: int = 0) -> list[CursoNoSQL]:
        return self.curso_repo.list_all(limit=limit, offset=offset)

    def update_curso(self, codigo: str, data: CursoNoSQLUpdate) -> CursoNoSQL:
        if self.curso_repo.get_by_key(codigo) is None:
            raise NoSQLNotFoundError(f"Curso '{codigo}' não encontrado.")
        try:
            updated = self.curso_repo.update(codigo, data)
            assert updated is not None
            return updated
        except RepositorySchemaError as exc:
            raise NoSQLDomainError(
                f"Atualização rejeitada pelo $jsonSchema do MongoDB: {exc}",
                constraint="MongoDB $jsonSchema",
            ) from exc

    def delete_curso(self, codigo: str) -> CursoNoSQL:
        if self.curso_repo.get_by_key(codigo) is None:
            raise NoSQLNotFoundError(f"Curso '{codigo}' não encontrado.")
        dependent = self.vinculo_repo.find_one({"curso_codigo": codigo})
        if dependent is not None:
            raise NoSQLIntegrityError(
                f"Remoção bloqueada (RESTRICT): o curso '{codigo}' possui o vínculo '{dependent.id_vinculo}'.",
                field="codigo",
                constraint="ON DELETE RESTRICT (vinculos.curso_codigo -> cursos.codigo)",
                suggestion=f"Remova antes o vínculo '{dependent.id_vinculo}' antes de excluir este curso.",
            )
        deleted = self.curso_repo.delete(codigo)
        assert deleted is not None
        return deleted

    # -------------------------------------------------------------------------
    # Estudantes
    # -------------------------------------------------------------------------

    def create_estudante(self, data: EstudanteNoSQLCreate) -> EstudanteNoSQL:
        if self.estudante_repo.get_by_key(data.matricula) is not None:
            raise NoSQLIntegrityError(
                f"Chave primária duplicada: já existe estudante com matrícula '{data.matricula}'.",
                field="matricula",
                constraint="PK / Unique Index (uq_estudante_matricula)",
                suggestion="Use uma matrícula diferente ou edite o estudante existente.",
            )
        self._require_usuario_cpf(data.usuario_cpf)
        existing_link = self.estudante_repo.find_one({"usuario_cpf": data.usuario_cpf})
        if existing_link is not None:
            raise NoSQLIntegrityError(
                f"Restrição 1:1 violada: o usuário CPF '{data.usuario_cpf}' já é o estudante '{existing_link.matricula}'.",
                field="usuario_cpf",
                constraint="Unique Index (uq_estudante_usuario_cpf)",
                suggestion="Selecione outro usuário ou crie um novo usuário para este estudante.",
            )
        try:
            return self.estudante_repo.create(data)
        except RepositoryDuplicateError as exc:
            raise NoSQLIntegrityError(
                f"Violação de chave única ao criar estudante: {exc}",
                constraint="Unique Index MongoDB",
            ) from exc
        except RepositorySchemaError as exc:
            raise NoSQLDomainError(
                f"Documento rejeitado pelo $jsonSchema do MongoDB: {exc}",
                constraint="MongoDB $jsonSchema",
            ) from exc

    def list_estudantes(self, *, limit: int | None = None, offset: int = 0) -> list[EstudanteNoSQL]:
        return self.estudante_repo.list_all(limit=limit, offset=offset)

    def update_estudante(self, matricula: str, data: EstudanteNoSQLUpdate) -> EstudanteNoSQL:
        if self.estudante_repo.get_by_key(matricula) is None:
            raise NoSQLNotFoundError(f"Estudante '{matricula}' não encontrado.")
        changes = data.model_dump(exclude_unset=True)
        if "usuario_cpf" in changes and changes["usuario_cpf"] is not None:
            self._require_usuario_cpf(changes["usuario_cpf"])
            existing_link = self.estudante_repo.find_one({"usuario_cpf": changes["usuario_cpf"]})
            if existing_link is not None and existing_link.matricula != matricula:
                raise NoSQLIntegrityError(
                    f"Restrição 1:1 violada: CPF '{changes['usuario_cpf']}' já está associado ao estudante '{existing_link.matricula}'.",
                    field="usuario_cpf",
                    constraint="Unique Index (uq_estudante_usuario_cpf)",
                )
        try:
            updated = self.estudante_repo.update(matricula, data)
            assert updated is not None
            return updated
        except RepositoryDuplicateError as exc:
            raise NoSQLIntegrityError(
                f"Violação de chave única ao atualizar estudante: {exc}",
                constraint="Unique Index MongoDB",
            ) from exc
        except RepositorySchemaError as exc:
            raise NoSQLDomainError(
                f"Atualização rejeitada pelo $jsonSchema do MongoDB: {exc}",
                constraint="MongoDB $jsonSchema",
            ) from exc

    def delete_estudante(self, matricula: str) -> EstudanteNoSQL:
        if self.estudante_repo.get_by_key(matricula) is None:
            raise NoSQLNotFoundError(f"Estudante '{matricula}' não encontrado.")
        dependent = self.vinculo_repo.find_one({"estudante_matricula": matricula})
        if dependent is not None:
            raise NoSQLIntegrityError(
                f"Remoção bloqueada (RESTRICT): o estudante '{matricula}' possui o vínculo '{dependent.id_vinculo}'.",
                field="matricula",
                constraint="ON DELETE RESTRICT (vinculos.estudante_matricula -> estudantes.matricula)",
                suggestion=f"Remova antes o vínculo '{dependent.id_vinculo}' para excluir este estudante.",
            )
        deleted = self.estudante_repo.delete(matricula)
        assert deleted is not None
        return deleted

    # -------------------------------------------------------------------------
    # Vínculos
    # -------------------------------------------------------------------------

    def create_vinculo(self, data: VinculoNoSQLCreate) -> VinculoNoSQL:
        if self.vinculo_repo.get_by_key(data.id_vinculo) is not None:
            raise NoSQLIntegrityError(
                f"Chave primária duplicada: já existe vínculo '{data.id_vinculo}'.",
                field="id_vinculo",
                constraint="PK / Unique Index (uq_vinculo_id)",
            )
        self._require_estudante_matricula(data.estudante_matricula)
        self._require_curso_codigo(data.curso_codigo)
        dup_pair = self.vinculo_repo.find_one(
            {
                "estudante_matricula": data.estudante_matricula,
                "curso_codigo": data.curso_codigo,
            }
        )
        if dup_pair is not None:
            raise NoSQLIntegrityError(
                f"Vínculo duplicado: o estudante '{data.estudante_matricula}' já possui vínculo com o curso '{data.curso_codigo}' ({dup_pair.id_vinculo}).",
                field="estudante_matricula",
                constraint="Unique Compound Index (uq_vinculo_estudante_curso)",
                suggestion="Atualize o status do vínculo existente em vez de criar duplicado.",
            )
        try:
            return self.vinculo_repo.create(data)
        except RepositoryDuplicateError as exc:
            raise NoSQLIntegrityError(
                f"Violação de chave única ao criar vínculo: {exc}",
                constraint="Unique Index MongoDB",
            ) from exc
        except RepositorySchemaError as exc:
            raise NoSQLDomainError(
                f"Documento rejeitado pelo $jsonSchema do MongoDB: {exc}",
                constraint="MongoDB $jsonSchema",
            ) from exc

    def list_vinculos(self, *, limit: int | None = None, offset: int = 0) -> list[VinculoNoSQL]:
        return self.vinculo_repo.list_all(limit=limit, offset=offset)

    def update_vinculo(self, id_vinculo: str, data: VinculoNoSQLUpdate) -> VinculoNoSQL:
        current = self.vinculo_repo.get_by_key(id_vinculo)
        if current is None:
            raise NoSQLNotFoundError(f"Vínculo '{id_vinculo}' não encontrado.")
        changes = data.model_dump(exclude_unset=True)
        target_estudante = changes.get("estudante_matricula") or current.estudante_matricula
        target_curso = changes.get("curso_codigo") or current.curso_codigo
        if "estudante_matricula" in changes and changes["estudante_matricula"] is not None:
            self._require_estudante_matricula(changes["estudante_matricula"])
        if "curso_codigo" in changes and changes["curso_codigo"] is not None:
            self._require_curso_codigo(changes["curso_codigo"])

        effective_entrada = changes.get("data_entrada", current.data_entrada)
        effective_saida = changes.get("data_saida", current.data_saida)
        if (
            effective_entrada is not None
            and effective_saida is not None
            and effective_saida < effective_entrada
        ):
            raise NoSQLDomainError(
                "Regra de domínio violada: data_saida não pode ser anterior a data_entrada.",
                field="data_saida",
                constraint="Domínio Temporal de Vínculo",
                suggestion="Informe uma data de saída igual ou posterior à data de entrada.",
            )

        dup_pair = self.vinculo_repo.find_one(
            {
                "estudante_matricula": target_estudante,
                "curso_codigo": target_curso,
            }
        )
        if dup_pair is not None and dup_pair.id_vinculo != id_vinculo:
            raise NoSQLIntegrityError(
                f"Vínculo duplicado: '{target_estudante}' já está vinculado ao curso '{target_curso}'.",
                constraint="Unique Compound Index (uq_vinculo_estudante_curso)",
            )
        try:
            updated = self.vinculo_repo.update(id_vinculo, data)
            assert updated is not None
            return updated
        except RepositoryDuplicateError as exc:
            raise NoSQLIntegrityError(
                f"Violação de chave única ao atualizar vínculo: {exc}",
                constraint="Unique Index MongoDB",
            ) from exc
        except RepositorySchemaError as exc:
            raise NoSQLDomainError(
                f"Atualização rejeitada pelo $jsonSchema do MongoDB: {exc}",
                constraint="MongoDB $jsonSchema",
            ) from exc

    def delete_vinculo(self, id_vinculo: str) -> VinculoNoSQL:
        if self.vinculo_repo.get_by_key(id_vinculo) is None:
            raise NoSQLNotFoundError(f"Vínculo '{id_vinculo}' não encontrado.")
        deleted = self.vinculo_repo.delete(id_vinculo)
        assert deleted is not None
        return deleted

    def seed_sample_data(self) -> dict[str, int]:
        """Popula registros de exemplo de forma idempotente caso as coleções estejam vazias."""
        created = {"usuarios": 0, "cursos": 0, "estudantes": 0, "vinculos": 0}
        sample_usuarios = [
            UsuarioNoSQLCreate(
                cpf="22222222201",
                nome="Ada Lovelace",
                data_nascimento=date(1995, 12, 10),
                email=["ada@ufs.br"],
                telefone=["79999990001"],
                login="ada.lovelace",
            ),
            UsuarioNoSQLCreate(
                cpf="22222222202",
                nome="Alan Turing",
                data_nascimento=date(1996, 6, 23),
                email=["alan@ufs.br"],
                telefone=["79999990002"],
                login="alan.turing",
            ),
        ]
        for user in sample_usuarios:
            if self.usuario_repo.get_by_key(user.cpf) is None:
                self.create_usuario(user)
                created["usuarios"] += 1

        sample_cursos = [
            CursoNoSQLCreate(
                codigo="CC-VESP",
                nome="Ciência da Computação",
                grau="Bacharelado",
                turno="Vespertino",
                campus="São Cristóvão",
                nivel="Graduação",
            ),
            CursoNoSQLCreate(
                codigo="SI-NOT",
                nome="Sistemas de Informação",
                grau="Bacharelado",
                turno="Noturno",
                campus="São Cristóvão",
                nivel="Graduação",
            ),
        ]
        for curso in sample_cursos:
            if self.curso_repo.get_by_key(curso.codigo) is None:
                self.create_curso(curso)
                created["cursos"] += 1

        sample_estudantes = [
            EstudanteNoSQLCreate(
                matricula="E101",
                usuario_cpf="22222222201",
                mc=9.1,
                ano_ingresso=2022,
            ),
            EstudanteNoSQLCreate(
                matricula="E102",
                usuario_cpf="22222222202",
                mc=8.4,
                ano_ingresso=2023,
            ),
        ]
        for est in sample_estudantes:
            if self.estudante_repo.get_by_key(est.matricula) is None:
                self.create_estudante(est)
                created["estudantes"] += 1

        sample_vinculos = [
            VinculoNoSQLCreate(
                id_vinculo="V-E101-CC",
                estudante_matricula="E101",
                curso_codigo="CC-VESP",
                data_entrada=date(2022, 3, 1),
                status="Ativo",
            ),
            VinculoNoSQLCreate(
                id_vinculo="V-E102-SI",
                estudante_matricula="E102",
                curso_codigo="SI-NOT",
                data_entrada=date(2023, 3, 1),
                status="Ativo",
            ),
        ]
        for vinc in sample_vinculos:
            if self.vinculo_repo.get_by_key(vinc.id_vinculo) is None:
                self.create_vinculo(vinc)
                created["vinculos"] += 1

        return created
