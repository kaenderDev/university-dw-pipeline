"""Demonstra o CRUD da Parte 2 no MongoDB mostrando o efeito de cada operação no banco.

O enunciado pede, para cada método, o efeito dele no banco. Este script executa as operações de
usuario, estudante, curso e vinculo e, antes e depois de cada uma, consulta a coleção direto no
MongoDB (documento e contagem). Mostra também as restrições recusando operações inválidas.
Tudo vai para a tela e para um arquivo em ``docs/evidencias/`` que pode ir no relatório.

Uso (na AWS, para a apresentação):
    python scripts/demo_crud_mongo.py

O script se recusa a rodar no mock em memória, porque a evidência precisa ser da AWS de verdade.
``--allow-fallback`` libera o mock apenas para ensaiar o roteiro. Os documentos criados usam
chaves de demonstração e são removidos no final do próprio script.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pydantic import ValidationError  # noqa: E402
from pymongo.errors import WriteError  # noqa: E402

from src.domain.models_nosql import (  # noqa: E402
    CursoNoSQLCreate,
    CursoNoSQLUpdate,
    EstudanteNoSQLCreate,
    EstudanteNoSQLUpdate,
    UsuarioNoSQLCreate,
    UsuarioNoSQLUpdate,
    VinculoNoSQLCreate,
    VinculoNoSQLUpdate,
)
from src.infrastructure import Config, MongoConnection  # noqa: E402
from src.infrastructure.config import _mask_mongo_uri  # noqa: E402
from src.services.nosql_errors import NoSQLServiceError  # noqa: E402
from src.services.nosql_service import NoSQLService  # noqa: E402

CPF = "99999999901"
LOGIN = "demo_crud"
CURSO = "DEMO"
MATRICULA = "DEMO001"
VINCULO = "DEMO-V1"


class Transcript:
    """Imprime e guarda o roteiro para gravar o arquivo de evidência."""

    def __init__(self) -> None:
        self.lines: list[str] = []

    def say(self, text: str = "") -> None:
        print(text)
        self.lines.append(text)

    def code(self, text: str) -> None:
        self.say("```json\n" + text + "\n```")

    def section(self, title: str) -> None:
        self.say(f"\n### {title}\n")


def _plain(value: Any) -> Any:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items() if key != "_id"}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value if isinstance(value, (str, int, float, bool)) or value is None else str(value)


class Demo:
    def __init__(self, connection: MongoConnection, out: Transcript) -> None:
        self.connection = connection
        self.service = NoSQLService(connection)
        self.out = out

    # --- consultas diretas ao MongoDB (o "efeito no banco") -----------------------------------
    def doc(self, collection: str, filtro: dict[str, Any]) -> str:
        found = self.connection.get_collection(collection).find_one(filtro)
        return json.dumps(_plain(found), ensure_ascii=False, indent=2) if found else "null  (documento não existe)"

    def count(self, collection: str) -> int:
        return int(self.connection.get_collection(collection).count_documents({}))

    def step(self, titulo: str, collection: str, filtro: dict[str, Any], action) -> Any:
        self.out.section(titulo)
        self.out.say(f"Antes: `{collection}` tem **{self.count(collection)}** documento(s). Consulta `find_one({filtro})`:")
        self.out.code(self.doc(collection, filtro))
        result = action()
        self.out.say(f"Depois: `{collection}` tem **{self.count(collection)}** documento(s). Consulta `find_one({filtro})`:")
        self.out.code(self.doc(collection, filtro))
        return result

    def refused(self, titulo: str, action) -> None:
        """Operação inválida: mostra a restrição que a recusou e confirma que o banco não mudou."""
        self.out.section(f"Restrição: {titulo}")
        totais = {name: self.count(name) for name in ("usuarios", "estudantes", "cursos", "vinculos")}
        try:
            action()
        except (NoSQLServiceError, ValidationError, WriteError) as exc:
            if isinstance(exc, ValidationError):
                constraint = "Pydantic (camada 1: domínio / NOT NULL)"
            elif isinstance(exc, WriteError):
                constraint = "MongoDB $jsonSchema (camada 3)"
            else:
                constraint = getattr(exc, "constraint", None) or type(exc).__name__
            self.out.say(f"Recusado por **{constraint}**:")
            self.out.code(str(exc).splitlines()[0][:300])
        else:
            self.out.say("**ATENÇÃO:** a operação foi aceita, e deveria ter sido recusada.")
        depois = {name: self.count(name) for name in totais}
        self.out.say(f"Contagens antes {totais} e depois {depois}: {'inalteradas' if totais == depois else 'ALTERADAS'}.")

    # --- limpeza de sobras de uma execução anterior --------------------------------------------
    def cleanup(self) -> None:
        for name, filtro in (
            ("vinculos", {"id_vinculo": VINCULO}),
            ("estudantes", {"matricula": MATRICULA}),
            ("cursos", {"codigo": CURSO}),
            ("usuarios", {"cpf": CPF}),
        ):
            self.connection.get_collection(name).delete_many(filtro)

    # --- roteiro -------------------------------------------------------------------------------
    def run(self) -> None:
        s = self.service
        self.cleanup()

        # CREATE
        self.step("CREATE usuario", "usuarios", {"cpf": CPF}, lambda: s.create_usuario(
            UsuarioNoSQLCreate(cpf=CPF, nome="Usuário Demo", data_nascimento=date(2000, 1, 15),
                               email=["demo@ufs.br"], telefone=["79999990000"], login=LOGIN, senha="demo")))
        self.step("CREATE curso", "cursos", {"codigo": CURSO}, lambda: s.create_curso(
            CursoNoSQLCreate(codigo=CURSO, nome="Curso de Demonstração", grau="Bacharelado",
                             turno="Noturno", campus="São Cristóvão", nivel="Graduação")))
        self.step("CREATE estudante", "estudantes", {"matricula": MATRICULA}, lambda: s.create_estudante(
            EstudanteNoSQLCreate(matricula=MATRICULA, usuario_cpf=CPF, mc=7.5, ano_ingresso=2026)))
        self.step("CREATE vinculo", "vinculos", {"id_vinculo": VINCULO}, lambda: s.create_vinculo(
            VinculoNoSQLCreate(id_vinculo=VINCULO, estudante_matricula=MATRICULA, curso_codigo=CURSO,
                               data_entrada=date(2026, 3, 1), status="Ativo")))

        # READ
        self.out.section("READ (listagem e busca por chave)")
        self.out.say(f"`list_usuarios()` retornou {len(s.list_usuarios())} usuário(s); "
                     f"`list_estudantes()` {len(s.list_estudantes())}; `list_cursos()` {len(s.list_cursos())}; "
                     f"`list_vinculos()` {len(s.list_vinculos())}.")
        self.out.say("Busca do vínculo criado direto no banco:")
        self.out.code(self.doc("vinculos", {"id_vinculo": VINCULO}))

        # UPDATE
        self.step("UPDATE usuario (nome e telefone)", "usuarios", {"cpf": CPF}, lambda: s.update_usuario(
            CPF, UsuarioNoSQLUpdate(nome="Usuário Demo Atualizado", telefone=["79988887777"])))
        self.step("UPDATE curso (turno)", "cursos", {"codigo": CURSO}, lambda: s.update_curso(
            CURSO, CursoNoSQLUpdate(turno="Matutino")))
        self.step("UPDATE estudante (mc)", "estudantes", {"matricula": MATRICULA}, lambda: s.update_estudante(
            MATRICULA, EstudanteNoSQLUpdate(mc=9.0)))
        self.step("UPDATE vinculo (status e data de saída)", "vinculos", {"id_vinculo": VINCULO}, lambda: s.update_vinculo(
            VINCULO, VinculoNoSQLUpdate(status="Graduado", data_saida=date(2026, 12, 15))))

        # Restrições (operações inválidas são recusadas e não alteram o banco)
        self.refused("chave primária duplicada (usuário com o mesmo CPF)", lambda: s.create_usuario(
            UsuarioNoSQLCreate(cpf=CPF, nome="Duplicado")))
        self.refused("login duplicado (UNIQUE)", lambda: s.create_usuario(
            UsuarioNoSQLCreate(cpf="99999999902", nome="Outro", login=LOGIN)))
        self.refused("integridade referencial (estudante com CPF inexistente)", lambda: s.create_estudante(
            EstudanteNoSQLCreate(matricula="DEMO002", usuario_cpf="00000000001", ano_ingresso=2026)))
        self.refused("domínio (status fora dos valores permitidos)", lambda: VinculoNoSQLCreate(
            id_vinculo="DEMO-V2", estudante_matricula=MATRICULA, curso_codigo=CURSO, status="Suspenso"))  # type: ignore[arg-type]
        self.refused("domínio (mc fora de 0 a 10)", lambda: EstudanteNoSQLCreate(
            matricula="DEMO003", usuario_cpf=CPF, mc=11, ano_ingresso=2026))
        self.refused("ON DELETE RESTRICT (curso com vínculo)", lambda: s.delete_curso(CURSO))
        self.refused("$jsonSchema do MongoDB (escrita direta com campo obrigatório ausente)",
                     lambda: self.connection.get_collection("estudantes").insert_one({"matricula": "DEMO004"}))

        # DELETE (ordem inversa das dependências)
        self.step("DELETE vinculo", "vinculos", {"id_vinculo": VINCULO}, lambda: s.delete_vinculo(VINCULO))
        self.step("DELETE estudante", "estudantes", {"matricula": MATRICULA}, lambda: s.delete_estudante(MATRICULA))
        self.step("DELETE curso", "cursos", {"codigo": CURSO}, lambda: s.delete_curso(CURSO))
        self.step("DELETE usuario", "usuarios", {"cpf": CPF}, lambda: s.delete_usuario(CPF))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--env", type=Path, default=None, help="caminho do .env")
    parser.add_argument("--allow-fallback", action="store_true", help="permite o mock em memória (só para ensaio)")
    parser.add_argument("--evidence-dir", type=Path, default=PROJECT_ROOT / "docs" / "evidencias")
    args = parser.parse_args()

    config = Config.from_env(args.env)
    connection = MongoConnection(config)
    if connection.is_local_fallback and not args.allow_fallback:
        print(f"[ERRO] Sem conexão com o MongoDB da AWS ({connection.fallback_reason}).")
        print("       A evidência precisa ser da AWS. Corrija o .env/rede (ou use --allow-fallback só para ensaiar).")
        return 1

    out = Transcript()
    agora = datetime.now(timezone.utc)
    banco = "FALLBACK LOCAL (mock em memória), não vale como evidência da AWS" if connection.is_local_fallback else "AWS"
    out.say("# Evidência do CRUD NoSQL (Parte 2)\n")
    out.say(f"- Data (UTC): {agora:%Y-%m-%d %H:%M:%S}")
    out.say(f"- Banco ativo: **{banco}**")
    out.say(f"- URI: `{_mask_mongo_uri(config.mongo_uri) if config.mongo_uri else '(vazia)'}`  ·  database: `{connection.database_name}`")

    try:
        Demo(connection, out).run()
    finally:
        # garante que nenhuma chave de demonstração fique no banco, mesmo se algo falhar no meio
        Demo(connection, Transcript()).cleanup()

    args.evidence_dir.mkdir(parents=True, exist_ok=True)
    destino = args.evidence_dir / f"crud_mongo_{agora:%Y%m%d_%H%M%S}{'_FALLBACK' if connection.is_local_fallback else ''}.md"
    destino.write_text("\n".join(out.lines) + "\n", encoding="utf-8")
    print(f"\nEvidência gravada em {destino}")
    connection.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
