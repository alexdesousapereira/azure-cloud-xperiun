"""Ingestão dos CSVs da Landing em tabelas Delta na camada Bronze."""

import os

import duckdb
from deltalake import DeltaTable
from deltalake.writer import write_deltalake
from dotenv import load_dotenv

TABLES = (
    "brands", "categories", "customers", "products", "staffs",
    "stores", "order_items", "orders", "stocks",
)


def _config() -> tuple[str, dict[str, str]]:
    load_dotenv()
    names = (
        "AZURE_STORAGE_ACCOUNT_NAME", "AZURE_STORAGE_ACCESS_KEY",
        "AZURE_STORAGE_CLIENT_ID", "AZURE_STORAGE_CLIENT_SECRET",
        "AZURE_STORAGE_TENANT_ID",
    )
    values = {name: os.getenv(name) for name in names}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise RuntimeError(f"Variáveis ausentes no .env: {', '.join(missing)}")
    return values["AZURE_STORAGE_ACCOUNT_NAME"], values  # type: ignore[return-value]



def run() -> None:
    account_name, storage_options = _config()
    con = duckdb.connect()
    try:
        con.execute("INSTALL azure; LOAD azure;")
        # DuckDB usa o Service Principal para ler os CSVs via ABFSS.
        con.execute(
            """CREATE OR REPLACE SECRET azure_spn (
                TYPE AZURE, PROVIDER SERVICE_PRINCIPAL,
                TENANT_ID ?, CLIENT_ID ?, CLIENT_SECRET ?, ACCOUNT_NAME ?
            )""",
            [
                storage_options["AZURE_STORAGE_TENANT_ID"],
                storage_options["AZURE_STORAGE_CLIENT_ID"],
                storage_options["AZURE_STORAGE_CLIENT_SECRET"],
                account_name,
            ],
        )

        for table in TABLES:
            df = con.sql(
                f"SELECT * FROM 'abfss://landing/bike_store/{table}.csv'"
            ).to_df()
            write_deltalake(
                f"az://bronze/vendas/{table}",
                df,
                mode="overwrite",
                storage_options=storage_options,
            )
            print(f"[bronze] Tabela criada: {table}")
    finally:
        con.close()


if __name__ == "__main__":
    run()
