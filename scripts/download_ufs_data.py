"""Baixa os CSVs abertos da UFS (dados.ufs.br) para hop/dados/.

O script só baixa: os arquivos são gravados exatamente como o portal os entrega.
Toda limpeza, padronização e junção é feita nos pipelines do Apache Hop.
"""

from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DESTINO_PADRAO = PROJECT_ROOT / "hop" / "dados"
PORTAL = "https://dados.ufs.br/dataset"
ANOS_TURMAS = range(2020, 2027)


def arquivos() -> dict[str, str]:
    """Mapeia o nome do arquivo local para a URL de download no portal."""
    urls = {
        "unidades_academicas.csv": f"{PORTAL}/unidades_academicas/resource/uni-csv-unidades-academicas-da-ufs/download/uni-csv-unidades-academicas-da-ufs.csv",
        "componentes_curriculares.csv": f"{PORTAL}/componentes_curriculares/resource/com-csv-componentes-curriculares-da-ufs/download/com-csv-componentes-curriculares-da-ufs.csv",
        "docentes.csv": f"{PORTAL}/docentes/resource/doc-csv-docentes-da-ufs/download/doc-csv-docentes-da-ufs.csv",
    }
    for ano in ANOS_TURMAS:
        urls[f"turmas_{ano}.csv"] = (
            f"{PORTAL}/turmas/resource/tur-csv-turmas-de-{ano}/download/tur-csv-turmas-de-{ano}.csv"
        )
    return urls


def baixar(url: str, destino: Path, timeout: int) -> int:
    """Baixa a URL para um arquivo temporário e só então substitui o destino."""
    temporario = destino.with_suffix(destino.suffix + ".part")
    with urllib.request.urlopen(url, timeout=timeout) as resposta:
        temporario.write_bytes(resposta.read())
    temporario.replace(destino)
    return destino.stat().st_size


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--destino", type=Path, default=DESTINO_PADRAO, help="pasta de saída (padrão: hop/dados)")
    parser.add_argument("--timeout", type=int, default=120, help="timeout de cada download em segundos")
    args = parser.parse_args()

    args.destino.mkdir(parents=True, exist_ok=True)
    falhas = 0
    for nome, url in arquivos().items():
        try:
            tamanho = baixar(url, args.destino / nome, args.timeout)
            print(f"[OK] {nome} ({tamanho:,} bytes)")
        except OSError as erro:
            falhas += 1
            print(f"[ERRO] {nome}: {erro}", file=sys.stderr)

    print(f"{len(arquivos()) - falhas} de {len(arquivos())} arquivos em {args.destino}")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
