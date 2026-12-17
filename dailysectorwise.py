"""Daily snapshot of NSE sectoral / thematic indices, all in ONE table: dailysectorwise.

Source : NSE indexTrackerApi / getIndexData?index=<index short name>   (data[0] is the index row)
Table  : dailysectorwise (PostgreSQL 'marketdata'), one row per index per trading day.
         Key = (indexname, date), so running it again on the same day REPLACES that day's row;
         the last run of the day is what stays. Run it once after the close (around 16:00).
         'date' comes from NSE's own timestamp (timeVal), so a weekend run just
         refreshes Friday's row.

Columns (all as published by NSE, in this order), plus one added column:
  indexName, percChange, last, high, low, value, volume, ffm, full, icChange, icPerChange,
  pbRatio, peRatio, timeVal
  date            added: the trading date (YYYY-MM-DD) taken from NSE's own timestamp (timeVal)
Notes on units: value is Rs crore and volume is lakh shares; full is in rupees and ffm looks like free-float
market cap in Rs lakh crore (verify before relying on it). icChange / icPerChange are NSE's own fields
and are not the change from the previous close - use percChange for that.
"""
import time
from datetime import datetime
from urllib.parse import quote

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import pgstore  # PostgreSQL 'marketdata' tables

TABLE = "dailysectorwise"
pgstore.KEYS[TABLE] = ["indexname", "date"]   # so a re-run on the same day replaces the row

MAIN_URL = "https://www.nseindia.in"
API_URL = ("https://www.nseindia.in/api/NextApi/apiClient/indexTrackerApi"
           "?functionName=getIndexData&&index={index}")

dict1 = {"Nifty": "NIFTY 50",
         "NIFTY BANK": "NIFTY BANK",
         "NIFTY AUTO": "NIFTY AUTO",
         "NIFTY CEMENT": "NIFTY CEMENT",
         "NIFTY CHEMICALS": "NIFTY CHEMICALS",
         "NIFTY CONSUMER DURABLES": "NIFTY CONSR DURBL",
         "NIFTY FINANCIAL SERVICES 25/50": "NIFTY FINSRV25 50",
         "NIFTY FMCG": "NIFTY FMCG",
         "NIFTY HEALTHCARE INDEX": "NIFTY HEALTHCARE",
         "NIFTY IT": "NIFTY IT",
         "NIFTY MEDIA": "NIFTY MEDIA",
         "NIFTY METAL": "NIFTY METAL",
         "NIFTY MIDSMALL HEALTHCARE": "NIFTY MIDSML HLTH",
         "NIFTY MIDSMALL FINANCIAL SERVICES": "NIFTY MS FIN SERV",
         "NIFTY MIDSMALL IT & TELECOM": "NIFTY MS IT TELCM",
         "NIFTY OIL & GAS": "NIFTY OIL AND GAS",
         "NIFTY PHARMA": "NIFTY PHARMA",
         "NIFTY PSU BANK": "NIFTY PSU BANK",
         "NIFTY PRIVATE BANK": "NIFTY PVT BANK",
         "NIFTY REALTY": "NIFTY REALTY",
         "NIFTY REITS & REALTY": "NIFTY REITS REALTY",
         "NIFTY500 HEALTHCARE": "NIFTY500 HEALTH",
         "Nifty Total Market": "NIFTY TOTAL MKT"
         }

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
    'Referer': MAIN_URL,
    'Accept': 'application/json,text/plain,*/*',
    'Accept-Language': 'en-US,en;q=0.5',
}

# the columns kept from the API row, in this order
FIELDS = ['indexName', 'percChange', 'last', 'high', 'low',
          'value', 'volume', 'ffm', 'full', 'icChange',
          'icPerChange',
          'pbRatio', 'peRatio', 'timeVal']


def make_session():
    session = requests.Session()
    retry = Retry(total=2, backoff_factor=1,
                  status_forcelist=[429, 500, 502, 503, 504], allowed_methods=["GET"])
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.get(MAIN_URL, headers=HEADERS, timeout=10)  # sets the cookies NSE expects
    time.sleep(1)
    return session


def fetch_index(session, api_name):
    """One-row DataFrame for an index, or None if the call fails or returns nothing usable."""
    try:
        response = session.get(API_URL.format(index=quote(api_name)), headers=HEADERS, timeout=20)
        response.raise_for_status()
        row = response.json()['data'][0]
    except (requests.exceptions.RequestException, ValueError, KeyError, IndexError, TypeError) as e:
        print(f"  failed for {api_name}: {e}")
        return None
    if str(row.get('indexName', '')).strip().upper() != api_name.upper():
        print(f"  warning: asked for '{api_name}' but NSE returned '{row.get('indexName')}'")
    try:   # NSE's own timestamp, e.g. '17-Dec-2026 14:41'
        stamp = datetime.strptime(row['timeVal'], '%d-%b-%Y %H:%M')
    except (KeyError, ValueError, TypeError):
        stamp = datetime.now()
    df = pd.DataFrame([row]).reindex(columns=FIELDS)
    df['date'] = stamp.strftime('%Y-%m-%d')   # the one added column
    return df


if __name__ == "__main__":
    started = datetime.now()
    print("\n****************** Script run started at ...", started)
    session = make_session()
    frames, failed = [], []
    try:
        for name, api_name in dict1.items():
            df = fetch_index(session, api_name)
            if df is None:
                failed.append(name)
            else:
                frames.append(df)
            time.sleep(0.3)  # be gentle with NSE
    finally:
        session.close()

    if frames:
        allrows = pd.concat(frames, ignore_index=True)
        saved = pgstore.save(allrows, TABLE)   # one transaction: all rows or none
        print(allrows[['indexName', 'date', 'timeVal', 'last', 'percChange', 'peRatio', 'pbRatio']].to_string(index=False))
        print(f"Saved {saved} of {len(dict1)} indices to {TABLE}. Failed: {failed if failed else 'none'}")
    else:
        print("No data fetched, nothing saved.")
    print(f"The time taken to complete the task is {datetime.now() - started}")
