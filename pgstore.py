"""Read and write the PostgreSQL 'marketdata' tables used in place of the old SQLite files.

read() returns columns with the same names the SQLite tables had.
save() appends rows; rows with the same key are replaced, so re-running a job
does not create duplicates.
"""
import pandas as pd
from sqlalchemy import inspect, text

from db_reader import ENGINE

# Columns that identify a row, per table (lowercase)
KEYS = {
    "nsestock_t": ["date", "symbol"],
    "sma_vol": ["date", "stock"],
    "participant_oi": ["date", "clienttype"],
    "participant_vol": ["date", "clienttype"],
    "fnototal": ["date", "product"],
    "fuidx": ["date", "symbol"],
    "fustk": ["date", "symbol"],
    "fii": ["date", "product"],
    "cm_growth": ["date"],
    "fno_growth": ["date"],
    "mcap": ["date"],
    "idxsnapshot": ["sector", "date"],
    "grand_total": ["date", "time"],
    "tov_gnd_tot": ["segment", "instrument", "date", "time"],
    "tov_eq": ["segment", "instrument", "date", "time"],
    "tov_eq_drv": ["segment", "instrument", "date", "time"],
    "tov_cur_drv": ["segment", "instrument", "date", "time"],
    "tov_int_drv": ["segment", "instrument", "date", "time"],
    "tov_com_drv": ["segment", "instrument", "date", "time"],
    "tov_dbt": ["segment", "instrument", "date", "time"],
    "tov_egr": ["segment", "instrument", "date", "time"],
    "tov_mf": ["segment", "instrument", "date", "time"],
    "idx_liv": ["indexname", "date", "time"],
    "cm_total": ["date", "time"],
    "fno_total": ["date", "time"],
    "indices_adv": ["index", "date", "time"],
    "spur": ["symbol", "date", "time"],
    "niftybank": ["stock", "date", "time"],
    "eq_fu_buysell_qty": ["stock", "date", "time"],
    "mystock": ["stock", "date", "time"],
    "futuresindex": ["stock", "date", "time"],
    "nbfu_live": ["contract", "date", "time"],
    "niftyfu_live": ["contract", "date", "time"],
    "totalmkt_live": ["symbol", "date", "time"],
}

# Original column spelling (PostgreSQL stores most of them in lowercase)
_SECTOR = ("symbol Date Time High Low LTP chg chg% Adv Dec Unchg Tvol Tval Valchg Volchg "
           "Tavg Valchg% Volchg% Var% rto% ffmc Totavg").split()
_TOTALS = "Date Time Tvol Tval oival_lac noOfTrades averageTrade noOfOrders Ttrd Adv Dec Unchg pchg".split()
_ORDERS = ("Stock Date Time fetch_time Tbuy_eq Tsell_eq Tvalue_eq Tvol_eq High_eq PrChg_eq %Prchg_eq "
           "Ltp_eq Vwap_eq Ltp_fu PrChg_fu %Prchg_fu Tsell_fu Tbuy_fu Tvol_fu Tvalue_fu fuOI").split()
_PARTICIPANT = ("Date clienttype fuidxlong fuidxshort fustocklong fustockshort opidxcalllong "
                "opidxputlong opidxcallshort opidxputshort opstockcalllong opstockputlong "
                "opstockcallshort opstockputshort totlongcons totshortcons").split()
COLUMNS = {
    "nsestock_t": ("SYMBOL SERIES DATE PREV_CLOSE OPEN_PRICE HIGH_PRICE LOW_PRICE LAST_PRICE "
                   "CLOSE_PRICE AVG_PRICE TTL_TRD_QNTY TURNOVER_LACS NO_OF_TRADES DELIV_QTY DELIV_PER").split(),
    "sma_vol": ("Stock Date DlyRto_10 Pr_chg_% HiPr LTP AvgPr Vol Val_CR PvPr OPEN_PRICE LoPr ClPr "
                "NO_OF_TRADES DELIV_QTY DELIV_PER VolAvg_10 DlyAvg_10").split(),
    "participant_oi": _PARTICIPANT,
    "participant_vol": _PARTICIPANT,
    "fnototal": "Date product noofcons Trdvalrscrs avgval_lac".split(),
    "fuidx": ("Date symbol ValPerQty noofconsTrd TrdQty OIqtyasatendoftradinghrs "
              "totTrdvalrsincrs OI_eod_val_cr").split(),
    "fustk": "Date symbol Trdvalrs noofcons".split(),
    "fii": ("Date Product Buy_Amt_Cr Sell_Amt_Cr NetAmt_cr Buy_Contracts Sell_Contracts Netcon "
            "OI_Contracts OI_Amt_Cr").split(),
    "indices_adv": ("index Date Time last percChange high low previousClose value volume "
                    "advance_symbol decline_symbol total_symbol runtime").split(),
    "grand_total": _TOTALS,
    "cm_total": _TOTALS,
    "fno_total": _TOTALS,
    "eq_fu_buysell_qty": _ORDERS,
    "mystock": _ORDERS,
    "futuresindex": _ORDERS,
    "niftybank": _ORDERS,
}


def table_names() -> list[str]:
    return inspect(ENGINE).get_table_names()


def read(table: str, query: str | None = None, **params) -> pd.DataFrame:
    """Run a query (default: the whole table) and restore the original column names.

    Use :name placeholders in the query and pass the values as keyword arguments.
    """
    table = table.lower()
    with ENGINE.connect() as conn:
        df = pd.read_sql_query(text(query or f'SELECT * FROM "{table}"'), conn, params=params)
    names = {c.lower(): c for c in COLUMNS.get(table, _SECTOR)}
    return df.rename(columns=lambda c: names.get(c.lower(), c))


def _fit_to_table(df: pd.DataFrame, table: str, conn) -> pd.DataFrame:
    """Match column names and numeric types to an existing table."""
    existing = {c["name"].lower(): c for c in inspect(conn).get_columns(table)}
    for name in df.columns:
        if name.lower() not in existing:
            kind = "DOUBLE PRECISION" if pd.api.types.is_numeric_dtype(df[name]) else "TEXT"
            conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN "{name.lower()}" {kind}'))
    for name in list(df.columns):
        column = existing.get(name.lower())
        if column is None:
            df = df.rename(columns={name: name.lower()})
            continue
        numeric_column = str(column["type"]).split("(")[0] in (
            "BIGINT", "INTEGER", "REAL", "DOUBLE PRECISION", "NUMERIC")
        if numeric_column and not pd.api.types.is_numeric_dtype(df[name]):
            # NSE uses '-' and padded text for missing values; PostgreSQL needs numbers or NULL
            cleaned = df[name].astype(str).str.replace(",", "", regex=False).str.strip()
            df[name] = pd.to_numeric(cleaned, errors="coerce")
        df = df.rename(columns={name: column["name"]})
    return df


def _delete_matching(df: pd.DataFrame, table: str, conn) -> None:
    by_lower = {c.lower(): c for c in df.columns}
    keys = [k for k in KEYS.get(table, []) if k in by_lower]
    if not keys or len(keys) != len(KEYS[table]):
        return
    values = df[[by_lower[k] for k in keys]].dropna().drop_duplicates().astype(str)
    # Compare in the column's own type: fii.date is a timestamp, most others are text
    types = {c["name"]: str(c["type"]) for c in inspect(conn).get_columns(table)}
    arrays = ", ".join(f"CAST(:k{i} AS text[])" for i in range(len(keys)))
    names = ", ".join(f"c{i}" for i in range(len(keys)))
    match = " AND ".join(f't."{k}" = CAST(v.c{i} AS {types[k]})' for i, k in enumerate(keys))
    conn.execute(text(f'DELETE FROM "{table}" t USING unnest({arrays}) AS v({names}) WHERE {match}'),
                 {f"k{i}": values.iloc[:, i].tolist() for i in range(len(keys))})


def save(df: pd.DataFrame, table: str, replace: bool = False) -> int:
    """Write df to a table. replace=True swaps out the whole table's rows."""
    table = table.lower()
    if df is None or df.empty:
        return 0
    out = df.copy()
    with ENGINE.begin() as conn:  # one transaction: all or nothing
        if inspect(conn).has_table(table):
            out = _fit_to_table(out, table, conn)
            if replace:
                conn.execute(text(f'DELETE FROM "{table}"'))
            else:
                _delete_matching(out, table, conn)
        else:
            out.columns = [c.lower() for c in out.columns]
        out.to_sql(table, conn, if_exists="append", index=False, method="multi", chunksize=1000)
    return len(out)
