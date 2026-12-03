import os
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.parse import quote

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import BASE_DIR, BASE_DIR_db  # machine-specific paths, see config.py

BASE_URL = "https://www.nseindia.in"
API_URL = BASE_URL + "/api/NextApi/apiClient/indexTrackerApi?functionName={fn}&index={index}"

# Your label -> the name NSE's indexTrackerApi accepts. Several display names
# (e.g. "Nifty Oil & Gas", "Nifty Healthcare Index") return empty data from this API.
INDICES = {
    "Nifty 50": "NIFTY 50",
    "Nifty Auto": "NIFTY AUTO",
    "Nifty Bank": "NIFTY BANK",
    "Nifty FMCG": "NIFTY FMCG",
    "Nifty IT": "NIFTY IT",
    "Nifty Media": "NIFTY MEDIA",
    "Nifty Metal": "NIFTY METAL",
    "Nifty Pharma": "NIFTY PHARMA",
    "Nifty PSU Bank": "NIFTY PSU BANK",
    "Nifty Realty": "NIFTY REALTY",
    "Nifty Healthcare Index": "NIFTY HEALTHCARE",
    "Nifty Consumer Durables": "NIFTY CONSR DURBL",
    "Nifty Oil & Gas": "NIFTY OIL AND GAS",
    "Nifty Chemicals": "NIFTY CHEMICALS",
    "Nifty Midsmall IT & Telecom": "NIFTY MS IT TELCM",
    "Nifty Cement": "NIFTY CEMENT",
}

ADV_COLS = ["advance_symbol", "decline_symbol", "total_symbol"]
IDX_COLS = ["last", "percChange", "high", "low", "previousClose", "timeVal", "value", "volume"]
MAX_WORKERS = 4  # small, to stay under NSE's rate limits
DB_PATH = os.path.join(BASE_DIR_db, "allindices_adv.db")
TABLE = "indices_adv"


def init_nse_session() -> requests.Session:
    """Creates an NSE session with retry logic and seeds initial cookies."""
    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        ),
        "Referer": BASE_URL,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    })
    retry = Retry(total=2, backoff_factor=1,
                  status_forcelist=[429, 500, 502, 503, 504], allowed_methods=["GET"])
    adapter = HTTPAdapter(max_retries=retry, pool_maxsize=MAX_WORKERS)
    session.mount("https://", adapter)
    session.get(BASE_URL, timeout=15)
    time.sleep(1)
    return session


def fetch_first(session: requests.Session, fn: str, nse_name: str) -> dict:
    """Returns the first record of the API's 'data' list, or {} if empty."""
    resp = session.get(API_URL.format(fn=fn, index=quote(nse_name)), timeout=15)
    resp.raise_for_status()
    data = resp.json().get("data") or [{}]
    return data[0]


def fetch_index(session: requests.Session, label: str, nse_name: str) -> "dict | None":
    """Fetches index data and advance/decline for one index, as one flat row."""
    try:
        idx = fetch_first(session, "getIndexData", nse_name)
        adv = fetch_first(session, "getAdvanceDecline", nse_name)
    except (requests.RequestException, ValueError) as e:
        print(f"Failed for {label}: {e}")
        return None
    if not idx or not adv:
        print(f"No data for {label} ({nse_name})")
        return None
    row = {"index": label}
    row.update({c: idx.get(c) for c in IDX_COLS})
    row.update({c: adv.get(c) for c in ADV_COLS})
    return row


def main() -> pd.DataFrame:
    runtime = datetime.now().strftime("%H:%M")  # when this run started, same for every index
    with init_nse_session() as session, ThreadPoolExecutor(MAX_WORKERS) as pool:
        rows = pool.map(lambda kv: fetch_index(session, *kv), INDICES.items())
        df = pd.DataFrame([r for r in rows if r])
    if df.empty:
        return df
    # NSE's timestamp, e.g. "03-Dec-2026 13:41" -> Date "2026-12-03", Time "13:41"
    ts = pd.to_datetime(df.pop("timeVal"), format="%d-%b-%Y %H:%M", errors="coerce")
    df.insert(1, "Date", ts.dt.strftime("%Y-%m-%d"))
    df.insert(2, "Time", ts.dt.strftime("%H:%M"))
    df.insert(3, "runtime", runtime)
    return df


def save_to_db(df: pd.DataFrame) -> None:
    """Appends the snapshot to SQLite, skipping rows already saved for the same Date/Time."""
    if df.empty:
        print("Nothing to save")
        return
    with sqlite3.connect(DB_PATH) as conn:
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (TABLE,)).fetchone()
        if exists:
            cols = {r[1] for r in conn.execute(f"PRAGMA table_info({TABLE})")}
            for col in df.columns.difference(list(cols)):  # e.g. runtime, added later
                conn.execute(f'ALTER TABLE {TABLE} ADD COLUMN "{col}" TEXT')
            saved = pd.read_sql(f'SELECT "index", Date, Time FROM {TABLE}', conn)
            df = df.merge(saved, on=["index", "Date", "Time"], how="left", indicator=True)
            df = df[df.pop("_merge") == "left_only"]
        df.to_sql(TABLE, conn, if_exists="append", index=False)
    print(f"Saved {len(df)} rows to {DB_PATH} ({TABLE})")


if __name__ == "__main__":
    start = time.perf_counter()
    print(f"*** Task started at {datetime.now()} *****")
    newpd = main()
    print(newpd.to_string(index=False))
    save_to_db(newpd)
    print(f"***** Script completed: {len(newpd)}/{len(INDICES)} indices "
          f"in {time.perf_counter() - start:.2f}s *****")
