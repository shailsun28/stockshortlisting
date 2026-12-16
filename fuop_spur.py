import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import time
import pandas as pd  # Ensure Pandas is installed
import pgstore  # PostgreSQL 'marketdata' tables
from sqlalchemy import text
from db_reader import ENGINE
import os
from datetime import datetime
from typing import Any
from config import BASE_DIR, BASE_DIR_db  # machine-specific paths, see config.py

starttime = datetime.now()
print("\2\n"+ " ******************  Script run started  at ...   ", starttime)
current_date = starttime.strftime('%Y-%m-%d')
current_time = starttime.strftime('%H:%M')
#api_url = "https://www.nseindia.com/api/equity-stockIndices?index=NIFTY 50"


def init_nse_session() -> requests.Session:
    """Creates an NSE session with retry logic and seeds initial cookies."""
    main_url = "https://www.nseindia.in"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        ),
        "Referer": "https://www.nseindia.in",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }

    session = requests.Session()
    session.headers.update(headers)

    retry = Retry(
        total=2,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)

    _ = session.get(main_url, timeout=15)
    time.sleep(1)
    return session

def fetch_json(api_url: str, session: requests.Session, delay: float = 0.5) -> Any:
    """Accepts a single API URL and returns its JSON response."""
    response = session.get(api_url, timeout=15)
    response.raise_for_status()
    if delay > 0:
        time.sleep(delay)
    return response.json()
nse_session = init_nse_session()

oi_url = "https://www.nseindia.com/api/live-analysis-oi-spurts-underlyings"
jsondata = fetch_json(oi_url, session=nse_session)
df = pd.json_normalize(jsondata['data'])


df['Time'] = current_time
df['Date'] = current_date

# Keep only today's snapshots: clear earlier days, but only once new data is in hand
if not df.empty:
    if 'spur' in pgstore.table_names():
        with ENGINE.begin() as conn:
            conn.execute(text('DELETE FROM spur WHERE date <> :today'), {"today": current_date})
    pgstore.save(df, 'spur')
#bank = df[nfcolumns]
endtime = datetime.now()
elapsed = endtime - starttime

# total seconds as float
total_seconds = elapsed.total_seconds()
# minutes and seconds
minutes = int(total_seconds // 60)
seconds = int(total_seconds % 60)
milliseconds = int((total_seconds - int(total_seconds)) * 1000)
print(f"The time taken to complete the task is {minutes}:{seconds:02d}.{milliseconds:03d}")