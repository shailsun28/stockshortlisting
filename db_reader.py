import os
import socket
from datetime import date, timedelta
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text

# Load password from .env if present (falls back to default if not set)
load_dotenv()

def get_engine():
    """Auto-selects localhost on Azure VM ('finvm1') or public IP on Mac mini."""
    host = "127.0.0.1" if socket.gethostname() == "finvm1" else "4.188.224.16"
    pg_user = os.getenv("PG_USER", "shail")
    pg_pass = os.getenv("PG_PASS", "ShailPostgres1")
    pg_db = os.getenv("PG_DB", "marketdata")

    db_url = f"postgresql+psycopg2://{pg_user}:{pg_pass}@{host}:5432/{pg_db}"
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

    Args:
        table_name: Name of the table (e.g., 'nsestock_t', 'spur', 'niftybank').
        days: Number of calendar days to look back from the table's latest date.
              Pass None to load the entire table.
        symbols: Optional list of stock symbols to filter (e.g., ['RELIANCE', 'TCS']).
        columns: Optional list of specific columns to fetch (reduces network transfer).
        custom_query: Optional raw SQL query (supports `{table}` placeholder).
    """
    inspector = inspect(ENGINE)
    if not inspector.has_table(table_name):
        raise ValueError(
            f"Table '{table_name}' does not exist. Available tables: {list_market_tables()}"
        )

    # 1. Execute custom query directly if provided
    if custom_query:
        final_sql = custom_query.format(table=f'"{table_name}"')
        with ENGINE.connect() as conn:
            return pd.read_sql_query(text(final_sql), conn)

    # 2. Inspect table columns to handle exact case ('date' vs 'DATE', 'symbol' vs 'SYMBOL')
    table_cols = [col["name"] for col in inspector.get_columns(table_name)]
    col_lookup = {c.lower(): c for c in table_cols}

    date_col = col_lookup.get("date") or col_lookup.get("timestamp")
    sym_col = col_lookup.get("symbol")

    # Select specific columns or all columns
    if columns:
        selected = [f'"{col_lookup.get(c.lower(), c)}"' for c in columns]
        select_clause = ", ".join(selected)
    else:
        select_clause = "*"

    where_clauses = []
    params = {}

    # 3. Filter for last N days relative to the latest date in that table
    if days is not None:
        if not date_col:
            raise ValueError(
                f"Table '{table_name}' has no 'date' column (columns: {table_cols}). Pass days=None."
            )
        where_clauses.append(
            f'"{date_col}"::date >= (SELECT MAX("{date_col}")::date - INTERVAL \':days days\' FROM "{table_name}")'
        )
        # Note: PostgreSQL interval parameter binding uses make_interval(days => :days)
        where_clauses[-1] = (
            f'"{date_col}"::date >= (SELECT MAX("{date_col}")::date - make_interval(days => :days) FROM "{table_name}")'
        )
        params["days"] = int(days)

    # 4. Optional symbol filtering (huge speedup for large tables like 'spur' or 'nsestock_t')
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

    # Normalize date column to pandas datetime/date if present
    if date_col and date_col in df.columns:
        df[date_col] = pd.to_datetime(df[date_col])

    return df
