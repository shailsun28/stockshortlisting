"""Live snapshot of NIFTY TOTAL MARKET: the index row plus every constituent stock.

Source : NSE marketWatchApi / getIndicesData (symbol=NIFTY TOTAL MKT)
Table  : totalmkt_live  (PostgreSQL 'marketdata'), one row per symbol per run.
         Key = (symbol, date, time), so re-running in the same minute replaces the rows.
         The index itself is stored as symbol 'NIFTY TOTAL MARKET' with is_index = 1,
         and only that row carries the advances / declines / unchanged counts.
"""
import time
from datetime import datetime

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import pgstore  # PostgreSQL 'marketdata' tables

TABLE = "totalmkt_live"
MAIN_URL = "https://www.nseindia.in"
API_URL = ("https://www.nseindia.in/api/NextApi/apiClient/marketWatchApi"
           "?functionName=getIndicesData&symbol=NIFTY%20TOTAL%20MKT")

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
    'Referer': MAIN_URL,
    'Accept': 'application/json,text/plain,*/*',
    'Accept-Language': 'en-US,en;q=0.5',
}

# NSE field -> stored column. Chart paths, identifier and other empty fields are left out.
COLUMNS = {
    'symbol': 'symbol', 'companyName': 'companyName', 'series': 'series',
    'lastPrice': 'lastPrice', 'change': 'change', 'pChange': 'pChange',
    'open': 'open', 'dayHigh': 'dayHigh', 'dayLow': 'dayLow', 'previousClose': 'previousClose',
    'totalTradedVolume': 'totalTradedVolume', 'totalTradedValue': 'totalTradedValue',
    'ffmc': 'ffmc', 'yearHigh': 'yearHigh', 'yearLow': 'yearLow',
    'nearWKH': 'nearWKH', 'nearWKL': 'nearWKL',
    'perChange30d': 'perChange30d', 'perChange365d': 'perChange365d',
    'lastUpdateTime': 'lastUpdateTime',
}


def fetch_totalmkt():
    """Return the 'data' dict from NSE, or None when the request fails."""
    session = requests.Session()
    retry = Retry(total=2, backoff_factor=1,
                  status_forcelist=[429, 500, 502, 503, 504], allowed_methods=["GET"])
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    try:
        session.get(MAIN_URL, headers=HEADERS, timeout=10)  # sets the cookies NSE expects
        time.sleep(1)
        response = session.get(API_URL, headers=HEADERS, timeout=20)
        response.raise_for_status()
        return response.json().get('data')
    except (requests.exceptions.RequestException, ValueError) as e:
        print(f"An error occurred: {e}")
        return None
    finally:
        session.close()


def build_frame(data, starttime):
    rows = data.get('data') or []
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df['is_index'] = (df['priority'] == 1).astype(int)   # priority 1 = the index row itself
    df = df[[c for c in COLUMNS if c in df.columns] + ['is_index']].rename(columns=COLUMNS)

    fetch_date, _, fetch_time = (data.get('timestamp') or '').partition(' ')
    df['Date'] = starttime.strftime('%Y-%m-%d')
    df['Time'] = starttime.strftime('%H:%M')
    df['Fetchdate'] = fetch_date            # exchange timestamp, e.g. 17-Dec-2026 / 11:19:39
    df['Fetchtime'] = fetch_time.strip()

    adu = data.get('aduCount') or {}
    for col, key in (('advances', 'advances'), ('declines', 'declines'), ('unchanged', 'unchange')):
        df[col] = None
        df.loc[df['is_index'] == 1, col] = adu.get(key)
    df['marketStatus'] = (data.get('marketStatus') or {}).get('marketStatus')
    return df


if __name__ == "__main__":
    starttime = datetime.now()
    print("\n****************** Script run started at ...", starttime)

    data = fetch_totalmkt()
    df = build_frame(data, starttime) if data else pd.DataFrame()
    if df.empty:
        print("No data fetched, nothing saved.")
    else:
        saved = pgstore.save(df, TABLE)
        print(f"Saved {saved} rows to {TABLE} (index row + {saved - int(df['is_index'].sum())} stocks)")
        print(df[df['is_index'] == 1].T.to_string())

    elapsed = datetime.now() - starttime
    print(f"The time taken to complete the task is {elapsed}")
