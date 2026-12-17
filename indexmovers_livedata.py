"""Live "Index Movers" snapshot: how many index points each constituent adds or takes away.

Source : NSE index tracker page, "Index Movers" -> View all
         indexTrackerApi?functionName=getContributionData&&index=<index>&&noofrecords=0&&flag=1
Table  : index_movers, one row per constituent per run
         Key = (indexname, symbol, date, time), so re-running in the same minute replaces the rows.
Columns: indexname, symbol, security, changepoints (index points contributed), changeper (stock %),
         ltp, prevclose, ispositive (Y/N), rnpositive, rnnegative (NSE's up / down rank), date, time
         The sum of changepoints over an index's rows is (about) the index's own point change.
Add more indices to INDICES (the name as on the index tracker page, e.g. "NIFTY 50").
"""
import time
from datetime import datetime
from urllib.parse import quote

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import pgstore  # PostgreSQL 'marketdata' tables

MAIN_URL = "https://www.nseindia.in"
API_URL = ("https://www.nseindia.in/api/NextApi/apiClient/indexTrackerApi"
           "?functionName=getContributionData&&index={index}&&noofrecords=0&&flag=1")
INDICES = ["NIFTY BANK", "NIFTY 50"]
TABLE = "index_movers"
pgstore.KEYS[TABLE] = ["indexname", "symbol", "date", "time"]

FIELDS = {  # NSE field -> column
    "icSymbol": "symbol", "icSecurity": "security", "changePoints": "changepoints",
    "changePer": "changeper", "lastTradedPrice": "ltp", "closePrice": "prevclose",
    "isPositive": "ispositive", "rnPositive": "rnpositive", "rnNegative": "rnnegative",
}
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
    'Referer': MAIN_URL,
    'Accept': 'application/json,text/plain,*/*',
    'Accept-Language': 'en-US,en;q=0.5',
}


def make_session():
    session = requests.Session()
    retry = Retry(total=2, backoff_factor=1,
                  status_forcelist=[429, 500, 502, 503, 504], allowed_methods=["GET"])
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.get(MAIN_URL, headers=HEADERS, timeout=10)  # sets the cookies NSE expects
    time.sleep(1)
    return session


def fetch_movers(session, index: str, starttime: datetime):
    """DataFrame with one row per constituent, or None if the call fails or is empty."""
    try:
        r = session.get(API_URL.format(index=quote(index)), headers=HEADERS, timeout=20)
        r.raise_for_status()
        rows = r.json().get("data") or []
    except (requests.exceptions.RequestException, ValueError) as e:
        print(f"  failed for {index}: {e}")
        return None
    if not rows:
        print(f"  no data for {index}")
        return None
    df = pd.DataFrame(rows).rename(columns=FIELDS).reindex(columns=list(FIELDS.values()))
    df.insert(0, "indexname", index)
    df["Date"] = starttime.strftime('%Y-%m-%d')
    df["Time"] = starttime.strftime('%H:%M')
    return df


if __name__ == "__main__":
    starttime = datetime.now()
    print("\n****************** Script run started at ...", starttime)
    session = make_session()
    try:
        for index in INDICES:
            df = fetch_movers(session, index, starttime)
            if df is None:
                continue
            pgstore.save(df, TABLE)
            top = df.sort_values("changepoints", ascending=False)
            up = ", ".join(f"{r.symbol} {r.changepoints:+.1f}" for r in top.head(3).itertuples())
            down = ", ".join(f"{r.symbol} {r.changepoints:+.1f}" for r in top.tail(3)[::-1].itertuples())
            print(f"{index}: {len(df)} stocks, net {df['changepoints'].sum():+.2f} pts | up: {up} | down: {down}")
            time.sleep(0.3)
    finally:
        session.close()
    print(f"The time taken to complete the task is {datetime.now() - starttime}")
