"""Transformações da camada Bronze para a camada Silver."""

import os

import duckdb
from deltalake import DeltaTable
from deltalake.writer import write_deltalake
from dotenv import load_dotenv


def _storage_options() -> dict[str, str]:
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
    return values  # type: ignore[return-value]


def _read(layer: str, table: str, options: dict[str, str]):
    return DeltaTable(
        f"az://{layer}/vendas/{table}", storage_options=options
    ).to_pandas()


def _write(df, table: str, options: dict[str, str], mode: str = "overwrite") -> None:
    write_deltalake(
        f"az://silver/vendas/{table}", df, mode=mode, storage_options=options
    )


def run() -> None:
    options = _storage_options()
    con = duckdb.connect()
    try:
        for table in (
            "brands", "categories", "customers", "order_items", "orders",
            "products", "staffs", "stocks", "stores",
        ):
            con.register(table, _read("bronze", table, options))

        order_sales = con.sql("""
            SELECT
                p.product_id, p.product_name, b.brand_name, ct.category_name,
                c.customer_id,
                concat_ws(' ', c.first_name, c.last_name) AS customer_name,
                s.staff_id,
                concat_ws(' ', s.first_name, s.last_name) AS staff_name,
                st.store_id, st.store_name, oi.order_id, oi.item_id,
                o.order_date, oi.quantity, oi.list_price, oi.discount
            FROM order_items oi
            LEFT JOIN orders o ON oi.order_id = o.order_id
            LEFT JOIN products p ON p.product_id = oi.product_id
            LEFT JOIN brands b ON p.brand_id = b.brand_id
            LEFT JOIN categories ct ON p.category_id = ct.category_id
            LEFT JOIN customers c ON o.customer_id = c.customer_id
            LEFT JOIN staffs s ON o.staff_id = s.staff_id
            LEFT JOIN stores st ON st.store_id = o.store_id
        """).to_df()
        _write(order_sales, "order_sales", options)
        print("[silver] Tabela criada: order_sales")

        stocks_snapshot = con.sql(
            "SELECT *, current_date AS dt_stock FROM stocks"
        ).to_df()
        # Snapshot é histórico: cada execução acrescenta a posição do dia.
        _write(stocks_snapshot, "stocks_snapshot", options, mode="append")
        print("[silver] Snapshot acrescentado: stocks_snapshot")
    finally:
        con.close()


if __name__ == "__main__":
    run()
