"""Save NSE's market turnover summary, one PostgreSQL table per segment.

    python3 marketstats_daily.py            # fetch and save
    python3 marketstats_daily.py --dry-run  # fetch and show the tables, save nothing
    python3 marketstats_daily.py --force    # save even if NSE's data is not from today

Meant to run once a day at 7 pm, after the market closes (see the cron line at the bottom).
Each row has Date and Time (when the script ran) and AsOnDate (the trading day NSE's figures belong to).
value and volume are stored in lakhs (100,000) in the columns value_lac and volume_lac.
"""
import argparse
import sys
import time
from datetime import datetime

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import pgstore

MAIN_URL = "https://www.nseindia.in"
API_URL = "https://www.nseindia.com/api/NextApi/apiClient?functionName=getMarketTurnoverSummary"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/91.0.4472.124 Safari/537.36",
    "Referer": "https://www.nseindia.in/market-data/stocks-traded",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

# Key in NSE's response -> PostgreSQL table (every word is 3 characters or fewer)
SEGMENT_TABLES = {
    "grandTotal":              "tov_gnd_tot",
    "equities":                "tov_eq",
    "equityDerivatives":       "tov_eq_drv",
    "currencyDerivatives":     "tov_cur_drv",
    "interestRateDerivatives": "tov_int_drv",
    "commodityDerivatives":    "tov_com_drv",
    "debt":                    "tov_dbt",
    "egr":                     "tov_egr",
    "mutualFund":              "tov_mf",
}
CURRENT_COLS = ["segment", "instrument", "premiumTurnover", "noOfTrades", "volume", "oivalue",
                "mktTimeStamp", "value", "averageTrade", "noOfOrders"]
LAKH = 100_000
LAKH_COLS = ["value", "volume"]  # saved as value_lac, volume_lac


def wanted(col: str) -> bool:
    """No column starting with 'prev' or containing 'Notional'."""
    return not col.lower().startswith("prev") and "notional" not in col.lower()


def drop_all_zero(df: pd.DataFrame) -> pd.DataFrame:
    """Drop numeric columns in which every row is 0."""
    numeric = df.apply(pd.to_numeric, errors="coerce")
    zero_cols = [c for c in df.columns if numeric[c].notna().all() and (numeric[c] == 0).all()]
    return df.drop(columns=zero_cols)


def to_lakhs(df: pd.DataFrame) -> pd.DataFrame:
    """value / volume divided by 100,000, renamed value_lac / volume_lac."""
    for col in LAKH_COLS:
        if col in df:
            df[f"{col}_lac"] = (pd.to_numeric(df[col], errors="coerce") / LAKH).round(2)
            df = df.drop(columns=[col])
    return df


def fetch_summary() -> dict:
    session = requests.Session()
    session.headers.update(HEADERS)
    retry = Retry(total=2, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504],
                  allowed_methods=["GET"])
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.mount("http://", HTTPAdapter(max_retries=retry))
    try:
        session.get(MAIN_URL, timeout=15)  # picks up the session cookies NSE wants
        time.sleep(1)
        response = session.get(API_URL, headers=HEADERS, timeout=30)
        response.raise_for_status()
        return response.json()
    finally:
        session.close()


def build_tables(data: dict, run_date: str, run_time: str) -> dict:
    """{table name: DataFrame} ready to save."""
    as_on_date = data["data"]["asOnDate"]  # e.g. '11-Dec-2026'
    tables = {}
    for key, table in SEGMENT_TABLES.items():
        frame = pd.json_normalize(data["data"][key])
        keep = [c for c in frame.columns if c in CURRENT_COLS and wanted(c)]
        out = to_lakhs(drop_all_zero(frame[keep]))
        out.insert(0, "Date", run_date)
        out.insert(1, "Time", run_time)
        out.insert(2, "AsOnDate", as_on_date)
        tables[table] = out
    return tables


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="show the tables, save nothing")
    parser.add_argument("--force", action="store_true", help="save even if the data is not from today")
    args = parser.parse_args()

    now = datetime.now()
    run_date, run_time = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    data = fetch_summary()
    as_on = datetime.strptime(data["data"]["asOnDate"], "%d-%b-%Y").strftime("%Y-%m-%d")
    if as_on != run_date and not args.force and not args.dry_run:
        # Holiday, or before the market opens: NSE still shows the last trading day
        print(f"{run_time}: NSE data is for {as_on}, not today ({run_date}); nothing saved.")
        return 0

    tables = build_tables(data, run_date, run_time)
    for table, df in tables.items():
        if args.dry_run:
            print(f"\n=== {table}: {df.shape[0]} rows x {df.shape[1]} columns ===")
            print(df.to_string(index=False))
        else:
            print(f"{table}: saved {pgstore.save(df, table)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())

# Cron (VM), every weekday at 7 pm:
# 0 19 * * 1-5 /usr/bin/python3 /home/shail/stockshortlisting/marketstats_daily.py >> /tmp/marketstats_daily.log 2>&1
