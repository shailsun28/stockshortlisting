"""Save NSE's market turnover summary every 2 minutes, one PostgreSQL table per segment (mintov_*).

    python3 marketstats_min.py            # fetch and save
    python3 marketstats_min.py --dry-run  # fetch and show the tables, save nothing
    python3 marketstats_min.py --force    # save even if NSE's data is not from today

Each row has Date and Time (when the script ran) and AsOnDate (the trading day NSE's figures belong to).
value and volume are saved exactly as NSE sends them (no conversion to lakhs).

From the same response it also writes the totals tables that allturnover.py used to fetch
separately (one NSE call instead of two every 2 minutes):
    grand_total, cm_total, fno_total   Tval in crore, Tvol in lakh, oival_lac in lakh,
                                       plus Adv/Dec/Unchg/Ttrd from getMarketStatistics;
                                       cm_total also has pchg (Nifty 50 % change, taken
                                       from indices_adv, NSE only if that has no row today)
The Total rows are picked by name: NSE added an "Others" row to equities in Nov 2026,
and picking by position had cm_total storing that row instead of the total.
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
STATS_URL = "https://www.nseindia.com/api/NextApi/apiClient?functionName=getMarketStatistics"
INDEX_URL = "https://www.nseindia.com/api/NextApi/apiClient?functionName=getIndexData"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/91.0.4472.124 Safari/537.36",
    "Referer": "https://www.nseindia.in/market-data/stocks-traded",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

# Key in NSE's response -> PostgreSQL table (every word is 3 characters or fewer)
SEGMENT_TABLES = {
    "grandTotal":              "mintov_gnd_tot",
    "equities":                "mintov_eq",
    "equityDerivatives":       "mintov_eq_drv",
    "currencyDerivatives":     "mintov_cur_drv",
    "interestRateDerivatives": "mintov_int_drv",
    "commodityDerivatives":    "mintov_com_drv",
    "debt":                    "mintov_dbt",
    "egr":                     "mintov_egr",
    "mutualFund":              "mintov_mf",
}
CURRENT_COLS = ["segment", "instrument", "premiumTurnover", "noOfTrades", "volume", "oivalue",
                "mktTimeStamp", "value", "averageTrade", "noOfOrders"]


def wanted(col: str) -> bool:
    """No column starting with 'prev' or containing 'Notional'."""
    return not col.lower().startswith("prev") and "notional" not in col.lower()


def drop_all_zero(df: pd.DataFrame) -> pd.DataFrame:
    """Drop numeric columns in which every row is 0."""
    numeric = df.apply(pd.to_numeric, errors="coerce")
    zero_cols = [c for c in df.columns if numeric[c].notna().all() and (numeric[c] == 0).all()]
    return df.drop(columns=zero_cols)


def nifty_pchg_from_db(run_date: str):
    """Latest Nifty 50 % change saved today by sectorindices_livedata.py, or None."""
    try:
        from sqlalchemy import text
        from db_reader import ENGINE
        with ENGINE.connect() as conn:
            row = conn.execute(text(
                "SELECT percchange FROM indices_adv WHERE index = 'Nifty 50' AND date = :d "
                "ORDER BY time DESC LIMIT 1"), {"d": run_date}).fetchone()
        return None if row is None else float(row[0])
    except Exception as e:  # the totals still save, pchg is fetched from NSE instead
        print(f"Could not read Nifty 50 from indices_adv: {e}")
        return None


def fetch_summary(run_date: str = None):
    """(turnover summary, market statistics or None, Nifty 50 % change or None).
    Only the summary is required; the other two feed the totals tables."""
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
        summary = response.json()

        stats = None
        try:
            r = session.get(STATS_URL, headers=HEADERS, timeout=30)
            r.raise_for_status()
            stats = r.json()
        except (requests.RequestException, ValueError) as e:
            print(f"getMarketStatistics failed: {e}")

        pchg = nifty_pchg_from_db(run_date) if run_date else None
        if pchg is None:
            try:
                r = session.get(INDEX_URL, headers=HEADERS, timeout=30)
                r.raise_for_status()
                first = r.json()["data"][0]
                pchg = first["percChange"] if first.get("indexName") == "NIFTY 50" else None
            except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as e:
                print(f"getIndexData failed: {e}")
        return summary, stats, pchg
    finally:
        session.close()


def total_row(rows, name="Total") -> pd.DataFrame:
    """The row whose instrument is `name` (falls back to the last row), as a 1-row frame."""
    rows = rows if isinstance(rows, list) else [rows]
    match = [r for r in rows if str(r.get("instrument", "")).strip().lower() == name.lower()]
    return pd.json_normalize(match[0] if match else rows[-1])


def build_totals(data: dict, stats, pchg, run_date: str, run_time: str) -> dict:
    """{grand_total, cm_total, fno_total: 1-row DataFrame}, laid out as allturnover.py saved them."""
    rename = {'volume': 'Tvol', 'value': 'Tval', 'oivalue': 'oival_lac'}
    gtcol = ['Date', 'Time', 'Tvol', 'Tval', 'oival_lac', 'noOfTrades', 'averageTrade', 'noOfOrders']
    eqcol = ['Date', 'Time', 'pchg', 'Tvol', 'Tval', 'noOfTrades', 'averageTrade', 'noOfOrders']

    snap = ((stats or {}).get('data') or {}).get('snapshotCapitalMarket') or {}
    advdec = pd.DataFrame([{'Ttrd': snap.get('total'), 'Adv': snap.get('advances'),
                            'Dec': snap.get('declines'), 'Unchg': snap.get('unchange')}])

    def shape(frame, cols):
        frame = frame.rename(columns=rename)
        frame['Tval'] = round(pd.to_numeric(frame['Tval'], errors='coerce') / 10000000, 3)
        frame['Tvol'] = round(pd.to_numeric(frame['Tvol'], errors='coerce') / 100000, 3)
        if 'oival_lac' in cols and 'oival_lac' in frame:
            frame['oival_lac'] = round(pd.to_numeric(frame['oival_lac'], errors='coerce') / 100000, 3)
        frame['Date'], frame['Time'] = run_date, run_time
        frame = frame.reindex(columns=cols)
        return pd.concat([frame.reset_index(drop=True), advdec], axis=1)

    d = data['data']
    eq = total_row(d['equities'])
    eq['pchg'] = pchg
    return {
        'grand_total': shape(total_row(d['grandTotal'], 'Grand Total'), gtcol),
        'cm_total': shape(eq, eqcol),
        'fno_total': shape(total_row(d['equityDerivatives']), gtcol),
    }


def build_tables(data: dict, run_date: str, run_time: str) -> dict:
    """{table name: DataFrame} ready to save."""
    as_on_date = data["data"]["asOnDate"]  # e.g. '11-Dec-2026'
    tables = {}
    for key, table in SEGMENT_TABLES.items():
        frame = pd.json_normalize(data["data"][key])
        keep = [c for c in frame.columns if c in CURRENT_COLS and wanted(c)]
        out = drop_all_zero(frame[keep])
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
    data, stats, pchg = fetch_summary(run_date)
    as_on = datetime.strptime(data["data"]["asOnDate"], "%d-%b-%Y").strftime("%Y-%m-%d")
    if as_on != run_date and not args.force and not args.dry_run:
        # Holiday, or before the market opens: NSE still shows the last trading day
        print(f"{run_time}: NSE data is for {as_on}, not today ({run_date}); nothing saved.")
        return 0

    tables = build_tables(data, run_date, run_time)
    tables.update(build_totals(data, stats, pchg, run_date, run_time))
    for table, df in tables.items():
        if args.dry_run:
            print(f"\n=== {table}: {df.shape[0]} rows x {df.shape[1]} columns ===")
            print(df.to_string(index=False))
        else:
            print(f"{table}: saved {pgstore.save(df, table)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())


