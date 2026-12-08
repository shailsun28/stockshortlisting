import os
import socket
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL
from config import BASE_DIR

# Load .env explicitly from machine-specific BASE_DIR
env_path = os.path.join(BASE_DIR, ".env")
load_dotenv(dotenv_path=env_path, override=True)

def get_engine():
    """Auto-selects localhost on Azure VM ('finvm1') or public IP on Mac mini."""
    host = "127.0.0.1" if socket.gethostname() == "finvm1" else "4.188.224.16"
    pg_user = os.getenv("PG_USER", "shail").strip()
    pg_pass = os.getenv("PG_PASS", "").strip()
    pg_db = os.getenv("PG_DB", "marketdata").strip()

    if not pg_pass:
        raise ValueError(f"PG_PASS not found! Checked .env at: {env_path}")

    # URL.create passes raw credentials directly to psycopg2 without URL-encoding bugs
    db_url = URL.create(
        drivername="postgresql+psycopg2",
        username=pg_user,
        password=pg_pass,
        host=host,
        port=5432,
        database=pg_db,
    )
    return create_engine(db_url, pool_pre_ping=True)

ENGINE = get_engine()

def list_market_tables(pattern: str = None) -> list[str]:
    """List all available tables in 'marketdata', optionally filtered by substring."""
    tables = sorted(inspect(ENGINE).get_table_names(schema="public"))
    if pattern:
        tables = [t for t in tables if pattern.lower() in t.lower()]
    return tables

def load_market_table(
    table_name: str,
    days: int = 365,
    symbols: list[str] = None,
    columns: list[str] = None,
    custom_query: str = None,
) -> pd.DataFrame:
    """
    Loads data from any table in PostgreSQL 'marketdata' into a DataFrame.
    """
    inspector = inspect(ENGINE)
    if not inspector.has_table(table_name):
        raise ValueError(
            f"Table '{table_name}' does not exist. Available tables: {list_market_tables()}"
        )

    if custom_query:
        final_sql = custom_query.format(table=f'"{table_name}"')
        with ENGINE.connect() as conn:
            return pd.read_sql_query(text(final_sql), conn)

    table_cols = [col["name"] for col in inspector.get_columns(table_name)]
    col_lookup = {c.lower(): c for c in table_cols}

    date_col = col_lookup.get("date") or col_lookup.get("timestamp")
    sym_col = col_lookup.get("symbol")

    if columns:
        selected = [f'"{col_lookup.get(c.lower(), c)}"' for c in columns]
        select_clause = ", ".join(selected)
    else:
        select_clause = "*"

    where_clauses = []
    params = {}

    if days is not None:
        if not date_col:
            raise ValueError(
                f"Table '{table_name}' has no 'date' column (columns: {table_cols}). Pass days=None."
            )
        where_clauses.append(
            f'"{date_col}"::date >= (SELECT MAX("{date_col}")::date - make_interval(days => :days) FROM "{table_name}")'
        )
        params["days"] = int(days)

    if symbols:
        if not sym_col:
            raise ValueError(f"Table '{table_name}' has no 'symbol' column.")
        where_clauses.append(f'"{sym_col}" = ANY(:symbols)')
        params["symbols"] = [s.strip().upper() for s in symbols]

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    order_sql = f'ORDER BY "{date_col}" DESC' if date_col else ""

    final_sql = f'SELECT {select_clause} FROM "{table_name}" {where_sql} {order_sql}'

    with ENGINE.connect() as conn:
        df = pd.read_sql_query(text(final_sql), conn, params=params)

    if date_col and date_col in df.columns:
        df[date_col] = pd.to_datetime(df[date_col])

    return df

if __name__ == "__main__":
    print(list_market_tables("nifty"))
    df_1yr = load_market_table("nsestock_t", days=365)
    print(df_1yr.shape)
    print(df_1yr.head())

