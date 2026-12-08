import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import time
import pandas as pd  # Ensure Pandas is installed
import sqlite3
import os
from datetime import datetime
from typing import Any
from config import BASE_DIR, BASE_DIR_db  # machine-specific paths, see config.py

starttime = datetime.now()
print("\n****************** Script run started at ...", starttime)

db_path = os.path.join(BASE_DIR_db, 'fnolivedata.db')
conn = sqlite3.connect(db_path)

current_date = starttime.strftime('%Y-%m-%d')
current_time = starttime.strftime('%H:%M')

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

niftyfu_url = "https://www.nseindia.com/api/liveEquity-derivatives?index=nse50_fut"
nfdata = fetch_json(niftyfu_url, session=nse_session)
df = pd.json_normalize(nfdata['data'][0])

#nbfu_url = "https://www.nseindia.com/api/liveEquity-derivatives?index=nifty_bank_fut"
df['Time'] = current_time
df['Date'] = current_date
fetch_date, fetch_time = nfdata['timestamp'].split()
df['Fetchdate'] = fetch_date
df['Fetchtime'] = fetch_time
reqcol = ['underlying', 'Date', 'Fetchtime','instrumentType', 'contract',
          'lastPrice', 'change','pChange','highPrice', 'lowPrice', 'volume',
          'totalTurnover', 'value', 'premiumTurnOver', 'underlyingValue',
          'openInterest', 'noOfTrades', 'Time']
dfnew = df[reqcol]

# Save to SQL table
table_name = "niftyfu_live"
dfnew.to_sql(table_name, conn, if_exists='append', index=False)
conn.close()
endtime = datetime.now()
elapsed = endtime - starttime
total_seconds = elapsed.total_seconds()
minutes = int(total_seconds // 60)
seconds = int(total_seconds % 60)
milliseconds = int((total_seconds - int(total_seconds)) * 1000)
print(f"The time taken to complete the task is {minutes}:{seconds:02d}.{milliseconds:03d}")
print(dfnew.shape)


