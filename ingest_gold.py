"""Criação das dimensões e fatos da camada Gold."""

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


def _write(df, table: str, options: dict[str, str]) -> None:
    write_deltalake(
        f"az://gold/vendas/{table}", df, mode="overwrite", storage_options=options
    )
    print(f"[gold] Tabela criada: {table}")


def run() -> None:
    options = _storage_options()
    con = duckdb.connect()
    try:
        con.register("order_sales", _read("silver", "order_sales", options))

        dimensions = {
            "dim_products": ("product", "product_id, product_name, brand_name, category_name"),
            "dim_customers": ("customer", "customer_id, customer_name"),
            "dim_staffs": ("staff", "staff_id, staff_name"),
            "dim_stores": ("store", "store_id, store_name"),
        }
        for table, (entity, columns) in dimensions.items():
            business_key = columns.split(",", 1)[0]
            df = con.sql(f"""
                SELECT
                    row_number() OVER (ORDER BY {business_key}) AS {entity}_sk,
                    {columns}, current_date AS data_criacao_registro
                FROM (SELECT DISTINCT {columns} FROM order_sales)
            """).to_df()
            _write(df, table, options)
            con.register(table, df)

        dim_date = con.sql("""
            SELECT
                row_number() OVER (ORDER BY date) AS date_sk,
                CAST(strftime(date, '%Y%m%d') AS INTEGER) AS date_id,
                date, year(date) AS year, month(date) AS month, day(date) AS day
            FROM generate_series(
                DATE '2010-01-01', DATE '2030-12-31', INTERVAL '1 DAY'
            ) AS dates(date)
        """).to_df()
        _write(dim_date, "dim_date", options)
        con.register("dim_date", dim_date)

        fact_sales = con.sql("""
            SELECT
                p.product_sk, c.customer_sk, st.staff_sk, s.store_sk, d.date_sk,
                os.item_id, os.order_id, os.order_date, os.quantity,
                os.list_price, os.discount,
                current_date AS data_criacao_registro
            FROM order_sales os
            LEFT JOIN dim_products p ON os.product_id = p.product_id
            LEFT JOIN dim_customers c ON os.customer_id = c.customer_id
            LEFT JOIN dim_staffs st ON os.staff_id = st.staff_id
            LEFT JOIN dim_stores s ON os.store_id = s.store_id
            LEFT JOIN dim_date d
                ON CAST(strftime(os.order_date, '%Y%m%d') AS INTEGER) = d.date_id
        """).to_df()
        _write(fact_sales, "fact_sales", options)

        con.register("stocks_snapshot", _read("silver", "stocks_snapshot", options))
        fact_stocks = con.sql("""
            SELECT
                p.product_sk, s.store_sk, d.date_sk, ss.quantity,
                current_date AS data_criacao_registro
            FROM stocks_snapshot ss
            LEFT JOIN dim_products p ON ss.product_id = p.product_id
            LEFT JOIN dim_stores s ON ss.store_id = s.store_id
            LEFT JOIN dim_date d
                ON CAST(strftime(ss.dt_stock, '%Y%m%d') AS INTEGER) = d.date_id
        """).to_df()
        _write(fact_stocks, "fact_stocks", options)
    finally:
        con.close()


if __name__ == "__main__":
    run()
