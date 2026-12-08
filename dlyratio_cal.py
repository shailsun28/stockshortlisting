import os
from datetime import datetime, date, timedelta
import pandas as pd
from sqlalchemy import inspect, text

from config import BASE_DIR
from db_reader import ENGINE, load_market_table

# --- Configuration and Setup ---
starttime = datetime.now()
print(f"The Task started at {starttime}. Please wait...")

today = date.today()
# today = today - timedelta(days=1)

INPUT_FILE = os.path.join(BASE_DIR, "NiftyStocks", "niftyallmarket")
print(f"Using stock symbol file: {INPUT_FILE}")

SOURCE_TABLE = "nsestock_t"
TARGET_TABLE = "sma_vol"

ROLLING_WINDOW = 10
LOOKBACK_LIMIT = 253
SQL_LOOKBACK_DAYS = 400

# --- 1. Data Loading from PostgreSQL ---
with open(INPUT_FILE, "r", encoding="utf-8") as f:
    stocks = [item.strip() for item in f if item.strip()]

print(f"Loaded {len(stocks)} symbols from {INPUT_FILE}")

full_df = load_market_table(
    table_name=SOURCE_TABLE,
    days=SQL_LOOKBACK_DAYS,
    symbols=stocks,
)
print(f"Fetched {len(full_df):,} rows from PostgreSQL '{SOURCE_TABLE}'")

# --- 2. Data Processing and Optimization ---
full_df.columns = [c.strip().upper() for c in full_df.columns]

rename_map = {
    "TURNOVER_LACS": "Val_CR",
    "TTL_TRD_QNTY": "Vol",
    "HIGH_PRICE": "HiPr",
    "LAST_PRICE": "LTP",
    "AVG_PRICE": "AvgPr",
    "DELIV_QTY": "DELIV_QTY",
    "CLOSE_PRICE": "ClPr",
    "PREV_CLOSE": "PvPr",
    "LOW_PRICE": "LoPr",
    "SYMBOL": "Stock",
    "DATE": "Date",
}
full_df.rename(columns=rename_map, inplace=True)

for col in ["DELIV_QTY", "DELIV_PER"]:
    if col in full_df.columns:
        full_df[col] = pd.to_numeric(full_df[col], errors="coerce")

full_df["Val_CR"] = (pd.to_numeric(full_df["Val_CR"], errors="coerce") / 100).round(3)
full_df["Date"] = pd.to_datetime(full_df["Date"]).dt.date

full_df.sort_values(by=["Stock", "Date"], ascending=[True, False], inplace=True)

g = full_df.groupby("Stock", sort=False)

full_df[f"DlyAvg_{ROLLING_WINDOW}"] = (
    g["DELIV_QTY"]
    .transform(lambda s: s.rolling(window=ROLLING_WINDOW, min_periods=ROLLING_WINDOW).mean().shift(-ROLLING_WINDOW))
    .round(1)
)
full_df[f"VolAvg_{ROLLING_WINDOW}"] = (
    g["Vol"]
    .transform(lambda s: s.rolling(window=ROLLING_WINDOW, min_periods=ROLLING_WINDOW).mean().shift(-ROLLING_WINDOW))
    .round(1)
)
full_df[f"DlyRto_{ROLLING_WINDOW}"] = full_df["DELIV_QTY"].div(full_df[f"DlyAvg_{ROLLING_WINDOW}"]).round(1)
full_df["Pr_chg_%"] = ((full_df["ClPr"] - full_df["PvPr"]) * 100 / full_df["PvPr"]).round(2)

processed_df = g.head(LOOKBACK_LIMIT).copy()

reorder_col = [
    "Stock", "Date", "DlyRto_10", "Pr_chg_%", "HiPr", "LTP", "AvgPr",
    "Vol", "Val_CR", "PvPr", "OPEN_PRICE", "LoPr", "ClPr",
    "NO_OF_TRADES", "DELIV_QTY", "DELIV_PER", "VolAvg_10", "DlyAvg_10",
]
processed_df = processed_df[reorder_col]

# --- 3. Export to PostgreSQL ('sma_vol') ---
target_date = today
todaydate_df = processed_df[processed_df["Date"] == target_date].copy()

if todaydate_df.empty:
    latest_avail = processed_df["Date"].max()
    print(f"Warning: No rows found for {target_date}. Latest date in data is {latest_avail}.")
else:
    inspector = inspect(ENGINE)
    if inspector.has_table(TARGET_TABLE):
        pg_cols = [c["name"] for c in inspector.get_columns(TARGET_TABLE)]
        col_map = {c.lower(): c for c in pg_cols}
        todaydate_df.rename(columns=lambda c: col_map.get(c.lower(), c.lower()), inplace=True)

        date_col_pg = col_map.get("date", "date")
        with ENGINE.begin() as conn:
            conn.execute(
                text(f'DELETE FROM "{TARGET_TABLE}" WHERE "{date_col_pg}"::date = :dt'),
                {"dt": target_date},
            )
    else:
        todaydate_df.columns = [c.lower() for c in todaydate_df.columns]

    todaydate_df.to_sql(
        name=TARGET_TABLE,
        con=ENGINE,
        if_exists="append",
        index=False,
        method="multi",
        chunksize=5000,
    )
    print(f"Inserted {len(todaydate_df):,} rows for {target_date} into PostgreSQL '{TARGET_TABLE}'.")

# --- Summary ---
endtime = datetime.now()
print(f"Total time taken: {endtime - starttime} | Completed at: {endtime}")
print(f"Processed total rows: {processed_df.shape[0]:,} | Target table: PostgreSQL '{TARGET_TABLE}'")
