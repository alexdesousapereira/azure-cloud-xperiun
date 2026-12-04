"""Upload dos CSVs locais para a camada Landing do Azure Data Lake."""

from pathlib import Path
import os

from azure.storage.filedatalake import DataLakeServiceClient
from dotenv import load_dotenv


def _credenciais() -> tuple[str, str]:
    load_dotenv()
    account_name = os.getenv("AZURE_STORAGE_ACCOUNT_NAME")
    access_key = os.getenv("AZURE_STORAGE_ACCESS_KEY")
    if not account_name or not access_key:
        raise RuntimeError(
            "Defina AZURE_STORAGE_ACCOUNT_NAME e AZURE_STORAGE_ACCESS_KEY no arquivo .env."
        )
    return account_name, access_key


def run(data_dir: str | Path) -> None:
    """Envia todos os arquivos CSV de ``data_dir`` para landing/bike_store."""
    source_dir = Path(data_dir).expanduser().resolve()
    arquivos = sorted(source_dir.glob("*.csv"))
    if not arquivos:
        raise FileNotFoundError(f"Nenhum arquivo CSV encontrado em: {source_dir}")

    account_name, access_key = _credenciais()
    service_client = DataLakeServiceClient(
        account_url=f"https://{account_name}.dfs.core.windows.net/",
        credential=access_key,
    )
    file_system = service_client.get_file_system_client(file_system="landing")
    directory = file_system.get_directory_client("bike_store")

    for caminho in arquivos:
        conteudo = caminho.read_bytes()
        file_client = directory.get_file_client(caminho.name)
        file_client.upload_data(conteudo, overwrite=True)
        print(f"[landing] Upload concluído: {caminho.name}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", help="Diretório que contém os arquivos CSV")
    run(parser.parse_args().data_dir)
