"""Executa o pipeline completo: Landing -> Bronze -> Silver -> Gold."""

import argparse
import sys
from pathlib import Path

from ingest_bronze import run as run_bronze
from ingest_gold import run as run_gold
from ingest_landing import run as run_landing
from ingest_silver import run as run_silver


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="Diretório dos CSVs. Obrigatório, exceto com --skip-landing.",
    )
    parser.add_argument(
        "--skip-landing",
        action="store_true",
        help="Inicia na Bronze quando os CSVs já estão na Landing.",
    )
    args = parser.parse_args()

    if not args.skip_landing and args.data_dir is None:
        parser.error("informe --data-dir ou use --skip-landing")

    stages = []
    if not args.skip_landing:
        stages.append(("Landing", lambda: run_landing(args.data_dir)))
    stages.extend([
        ("Bronze", run_bronze),
        ("Silver", run_silver),
        ("Gold", run_gold),
    ])

    try:
        for name, function in stages:
            print(f"\n=== Iniciando {name} ===")
            function()
        print("\nPipeline concluído com sucesso.")
        return 0
    except Exception as exc:
        print(f"\nPipeline interrompido: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
