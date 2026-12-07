"""Carrega as linhas do script original ``universidade`` nas 16 coleções do MongoDB.

Uso:
    python scripts/carregar_script_mongo.py                 # grava no MongoDB da AWS (.env)
    python scripts/carregar_script_mongo.py --allow-fallback  # valida o script no mock em memória

Cada linha passa pelas 3 camadas de restrição (Pydantic, integridade referencial e
$jsonSchema/índices únicos). A carga é idempotente: repetir não duplica documentos.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.infrastructure import Config, MongoConnection  # noqa: E402
from src.repositories.nosql.mongo_schema_validators import COLLECTION_SCHEMAS  # noqa: E402
from src.services.script_loader import DEFAULT_SCRIPT, ScriptLoader, ScriptLoadError  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--script", type=Path, default=DEFAULT_SCRIPT, help="arquivo SQL (padrão: schemas/universidade.sql)")
    parser.add_argument("--env", type=Path, default=None, help="caminho do .env")
    parser.add_argument(
        "--limpar",
        action="store_true",
        help="APAGA as 16 coleções antes de carregar (use se o banco tem dados de exemplo antigos)",
    )
    parser.add_argument("--yes", action="store_true", help="não pede confirmação do --limpar")
    parser.add_argument(
        "--allow-fallback",
        action="store_true",
        help="permite rodar no mock em memória (nada é gravado na AWS; serve para validar o script)",
    )
    args = parser.parse_args()

    connection = MongoConnection(Config.from_env(args.env))
    if connection.is_local_fallback and not args.allow_fallback:
        print(f"[ERRO] MongoDB da AWS indisponível ({connection.fallback_reason}).")
        print("       Nada foi gravado. Corrija o .env/rede ou use --allow-fallback só para validar o script.")
        return 1

    destino = "MOCK EM MEMÓRIA (nada persiste)" if connection.is_local_fallback else f"MongoDB AWS, banco '{connection.database_name}'"
    print(f"Destino: {destino}\nScript : {args.script}\n")

    if args.limpar:
        if not args.yes:
            resposta = input(f"Isto apaga as 16 coleções de '{connection.database_name}'. Digite o nome do banco para confirmar: ")
            if resposta.strip() != connection.database_name:
                print("Cancelado. Nada foi apagado.")
                return 1
        for collection in COLLECTION_SCHEMAS:
            connection.get_database().drop_collection(collection)
        print("Coleções apagadas.\n")

    try:
        report = ScriptLoader(connection).load_file(args.script)
    except ScriptLoadError as exc:
        print(f"[ERRO] {exc}")
        return 2

    print(f"{'coleção':<16}{'inseridos':>10}{'já existiam':>13}{'total no banco':>16}")
    for collection, inserted in report.inseridos.items():
        total = connection.get_collection(collection).count_documents({})
        print(f"{collection:<16}{inserted:>10}{report.ja_existiam[collection]:>13}{total:>16}")
    print(
        f"\nTotal: {report.total_inseridos} inserido(s), {report.total_ja_existiam} já existia(m), "
        f"{report.atualizacoes} UPDATE(s) de chefe de departamento aplicado(s)."
    )
    if report.divergentes:
        print(f"\n[ATENÇÃO] {len(report.divergentes)} linha(s) já existiam no banco com conteúdo DIFERENTE do script:")
        for item in report.divergentes[:10]:
            print(f"  - {item}")
        if len(report.divergentes) > 10:
            print(f"  ... e mais {len(report.divergentes) - 10}")
        print("  Provavelmente são dados de exemplo antigos. Para ficar igual ao script: --limpar")
    connection.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
