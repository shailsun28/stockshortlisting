import io
import os
import socket
import time
import warnings
from datetime import date, datetime, timedelta
from pathlib import Path
import pandas as pd
from jugaad_data.nse import full_bhavcopy_raw
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL

warnings.filterwarnings("ignore")

# 1. PostgreSQL Connection (auto-detects Azure VM vs. remote Mac mini)
HOST = "127.0.0.1" if socket.gethostname() == "finvm1" else "4.188.224.16"


def get_db_password() -> str:
    """Read DB_PASSWORD from the environment, else from .env next to this script."""
    password = os.environ.get("DB_PASSWORD")
    env_file = Path(__file__).resolve().parent / ".env"
    if not password and env_file.exists():
        for line in env_file.read_text().splitlines():
            key, _, value = line.partition("=")
            if key.strip() == "DB_PASSWORD":
                password = value.strip()
    if not password:
        raise SystemExit(f"DB_PASSWORD is not set. Add it to {env_file}")
    return password


DB_URL = URL.create(
    "postgresql+psycopg2",
    username="shail",
    password=get_db_password(),
    host=HOST,
    port=5432,
    database="marketdata",
)
engine = create_engine(DB_URL, pool_pre_ping=True)

TABLE_NAME = "nsestock_t"

# Date range: defaults to today (or set start_date = today - timedelta(days=5) to catch recent gaps)
today = date.today()
start_date = today
end_date = today


def get_table_columns() -> list[str]:
    """Fetch exact column names from PostgreSQL nsestock_t."""
    inspector = inspect(engine)
    if not inspector.has_table(TABLE_NAME):
        return []
    return [col["name"] for col in inspector.get_columns(TABLE_NAME)]


def get_existing_dates(date_col: str) -> set[date]:
    """Fetch all distinct dates already stored in PostgreSQL."""
    try:
        with engine.connect() as conn:
            query = text(f'SELECT DISTINCT "{date_col}" FROM "{TABLE_NAME}"')
            df_dates = pd.read_sql_query(query, conn)
            return set(pd.to_datetime(df_dates[date_col]).dt.date)
    except Exception as e:
        print(f"Error querying existing dates from PostgreSQL: {e}")
        return set()


def ensure_index(date_col: str, sym_col: str):
    """Ensure a composite index exists on (date, symbol) for fast queries."""
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    f'CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_date_sym '
                    f'ON "{TABLE_NAME}" ("{date_col}", "{sym_col}");'
                )
            )
    except Exception as e:
        print(f"Note creating index: {e}")


def process_date(current_date: date, db_columns: list[str]) -> bool:
    """Download Bhavcopy in memory, match PostgreSQL schema, and append."""
    try:
        # 1. Download raw CSV directly into memory
        raw_csv = full_bhavcopy_raw(current_date)

        # Guard: NSE returns HTML (<!DOCTYPE html> or <html>) if file isn't published yet
        if not raw_csv or raw_csv.lstrip().startswith("<"):
            print(f"[{current_date}] Bhavcopy not yet published by NSE (or holiday).")
            return False

        eqdf = pd.read_csv(io.StringIO(raw_csv))

        # 2. Clean column names and filter EQ series
        eqdf.rename(columns=lambda x: x.strip(), inplace=True)
        eqdf.rename(columns={"DATE1": "DATE"}, inplace=True)

        eqdf["SERIES"] = eqdf["SERIES"].astype(str).str.strip()
        eqdf = eqdf[eqdf["SERIES"] == "EQ"].copy()

        if eqdf.empty:
            print(f"[{current_date}] No EQ rows found.")
            return False

        # 3. Format DATE column
        eqdf["DATE"] = pd.to_datetime(
            eqdf["DATE"].astype(str).str.strip(), format="%d-%b-%Y"
        ).dt.date
        eqdf.sort_values(by=["DATE"], ascending=False, inplace=True)

        # 4. Align column casing & order with existing PostgreSQL table columns
        if db_columns:
            col_map = {c.lower(): c for c in db_columns}
            eqdf.rename(columns=lambda c: col_map.get(c.lower(), c.lower()), inplace=True)
            # Keep only columns that exist in the target table
            matching_cols = [c for c in db_columns if c in eqdf.columns]
            eqdf = eqdf[matching_cols]

        print(f"[{current_date}] Fetched eqdf shape: {eqdf.shape}")

        # 5. Append new rows directly to PostgreSQL
        eqdf.to_sql(
            name=TABLE_NAME,
            con=engine,
            if_exists="append",
            index=False,
            method="multi",
            chunksize=5000,
        )
        print(f"[{current_date}] Data appended to PostgreSQL '{TABLE_NAME}' successfully.")
        return True

    except Exception as e:
        print(f"[{current_date}] Skipped / Error: {e}")
        return False


def main():
    db_columns = get_table_columns()
    if not db_columns:
        print(f"Table '{TABLE_NAME}' not found in PostgreSQL.")
        return

    # Auto-detect exact casing of 'date' and 'symbol' columns in PostgreSQL
    date_col = next((c for c in db_columns if c.lower() == "date"), "date")
    sym_col = next((c for c in db_columns if c.lower() == "symbol"), "symbol")

    existing_dates = get_existing_dates(date_col)
    max_date_in_db = max(existing_dates) if existing_dates else None
    print(f"Connected to PostgreSQL at {HOST} | Max date in DB: {max_date_in_db}")

    current_date = start_date
    while current_date <= end_date:
        if current_date.weekday() >= 5:
            print(f"[{current_date}] Weekend. Skipping...")
        elif current_date in existing_dates:
            print(f"[{current_date}] Data is already in the database. Skipping...")
        else:
            print(f"[{current_date}] Processing data...")
            if process_date(current_date, db_columns):
                ensure_index(date_col, sym_col)
                if current_date < end_date:
                    time.sleep(1.0)

        current_date += timedelta(days=1)

    print("************* Completed *****************")
    print("The task completed at ", datetime.now())


if __name__ == "__main__":
    main()
