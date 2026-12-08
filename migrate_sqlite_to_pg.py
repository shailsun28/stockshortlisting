"""Copy rows that exist in the SQLite files but not in PostgreSQL.

Only adds rows; nothing in either database is changed or deleted.

    python3 migrate_sqlite_to_pg.py           # show what would be copied
    python3 migrate_sqlite_to_pg.py --apply   # copy it
"""
import io
import os
import sqlite3
import sys

import pandas as pd
from sqlalchemy import inspect, text

from config import BASE_DIR, BASE_DIR_db
from db_reader import ENGINE
from pgstore import KEYS, _fit_to_table

HOURLY_KEYS = ["stock", "date", "runtime"]
SECTOR_KEYS = ["symbol", "date", "time"]

SOURCES = {  # SQLite file: tables (None = every table in the file)
    "allindices_adv.db": ["indices_adv"],
    "allturnover.db": ["grand_total", "cm_total", "fno_total"],
    "deliveryavg.db": ["sma_vol"],
    "eq_fu_buysell_qty.db": None,
    "fnodailydata.db": ["participant_oi", "participant_vol", "fnototal", "fuidx", "fustk", "fii"],
    "fnolivedata.db": None,
    "fullbhavcopy.db": ["nsestock_t"],
    "fuopspur.db": ["spur"],
    "growth_nse_db.db": ["cm_growth", "fno_growth"],
    "idx_snapshot.db": ["idxsnapshot"],
    "idxfutures.db": None,
    "mcap.db": ["mcap"],
    "niftybank.db": ["niftybank"],
    "sector_calulated.db": None,
    "nsehourly.db": ["hrly_fno", "hrly_allmarket_nonfno", "hrly_mystock"],
}


# SQLite table names that are different in PostgreSQL
RENAMED = {("eq_fu_buysell_qty.db", "fno"): "eq_fu_buysell_qty"}


def keys_for(db: str, table: str) -> list[str]:
    if db == "sector_calulated.db":
        return SECTOR_KEYS
    if table.startswith("hrly_"):
        return HOURLY_KEYS
    return KEYS[table]


def key_frame(df: pd.DataFrame, keys: list[str]) -> pd.MultiIndex:
    """Comparable key values: trimmed text, and ISO timestamps cut to the date."""
    by_lower = {c.lower(): c for c in df.columns}
    parts = {}
    for k in keys:
        s = df[by_lower[k]].astype(str).str.strip()
        if k == "date":
            s = s.str.replace(r"^(\d{4}-\d{2}-\d{2})[ T].*", r"\1", regex=True)
        parts[k] = s
    return pd.MultiIndex.from_frame(pd.DataFrame(parts))


def copy_rows(df: pd.DataFrame, table: str, conn) -> None:
    """Fast bulk insert with PostgreSQL COPY."""
    types = {c["name"]: str(c["type"]) for c in inspect(conn).get_columns(table)}
    for col in df.columns:
        if types.get(col) in ("BIGINT", "INTEGER"):
            df[col] = pd.to_numeric(df[col], errors="coerce").round().astype("Int64")
    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False, na_rep="\\N")
    buf.seek(0)
    columns = ", ".join(f'"{c}"' for c in df.columns)
    with conn.connection.cursor() as cur:
        cur.copy_expert(f"COPY \"{table}\" ({columns}) FROM STDIN WITH (FORMAT csv, NULL '\\N')", buf)


def main(apply: bool) -> None:
    for db, tables in SOURCES.items():
        path = os.path.join(BASE_DIR if db == "nsehourly.db" else BASE_DIR_db, db)
        if not os.path.exists(path):
            print(f"{db}: not found, skipped")
            continue
        source = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        names = [r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        for name in [t for t in (tables or names) if t in names]:
            table = RENAMED.get((db, name), name.lower())
            try:
                df = pd.read_sql_query(f'SELECT * FROM "{name}"', source)
                keys = keys_for(db, table)
                with ENGINE.begin() as conn:
                    exists = inspect(conn).has_table(table)
                    if exists and not df.empty:
                        pg_cols = {c["name"].lower(): c["name"] for c in inspect(conn).get_columns(table)}
                        cols = ", ".join(f'"{pg_cols[k]}"' for k in keys)
                        have = pd.read_sql_query(text(f'SELECT DISTINCT {cols} FROM "{table}"'), conn)
                        new = df[~key_frame(df, keys).isin(key_frame(have, keys))]
                    else:
                        new = df
                    if not new.empty:  # copy each key once
                        new = new[~key_frame(new, keys).duplicated()]
                    note = "" if exists else " (new table)"
                    print(f"{db}:{table}: {len(new):,} of {len(df):,} rows missing{note}")
                    if apply and not new.empty:
                        new = new.copy()
                        if exists:
                            new = _fit_to_table(new, table, conn)
                            copy_rows(new, table, conn)
                        else:
                            new.columns = [c.lower() for c in new.columns]
                            new.to_sql(table, conn, index=False, method="multi", chunksize=1000)
            except Exception as e:
                print(f"{db}:{table}: FAILED {type(e).__name__}: {str(e)[:200]}")
        source.close()


if __name__ == "__main__":
    main("--apply" in sys.argv)
