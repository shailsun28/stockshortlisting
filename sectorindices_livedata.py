"""Live snapshot of NSE sectoral / thematic indices, one PostgreSQL table per index.

Source : NSE marketWatchApi / getIndicesData?symbol=<index short name>
Uses   : data['data']['aduCount']  (advances / declines)
         data['data']['data'][0]   (the index's own row)
Tables : table name = each word of the index name cut to 3 characters, joined by '_'
         e.g. NIFTY CONSUMER DURABLES -> nif_con_dur, NIFTY500 HEALTHCARE -> nif_500_hea
         Key = (symbol, date, time), so re-running in the same minute replaces the row.
"""
import re
import time
from datetime import datetime
from urllib.parse import quote

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import pgstore  # PostgreSQL 'marketdata' tables

MAIN_URL = "https://www.nseindia.in"
API_URL = ("https://www.nseindia.in/api/NextApi/apiClient/marketWatchApi"
           "?functionName=getIndicesData&symbol={symbol}")

dict1 = {"Nifty" : "NIFTY 50"
         "NIFTY AUTO": "NIFTY AUTO",
         "NIFTY BANK": "NIFTY BANK",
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

COLUMNS = ['symbol', 'pChange', 'lastPrice', 'dayHigh', 'dayLow', 'advances', 'declines',
           'totalTradedValue', 'totalTradedVolume', 'change',
           'previousClose', 'lastUpdateTime', 'nearWKH', 'nearWKL',
           'perChange30d']

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
    'Referer': MAIN_URL,
    'Accept': 'application/json,text/plain,*/*',
    'Accept-Language': 'en-US,en;q=0.5',
}


def table_name(index_name: str) -> str:
    """Each word (letters and digits are separate words) cut to 3 characters."""
    words = re.findall(r'[A-Za-z]+|\d+', index_name)
    return "_".join(w[:3].lower() for w in words)


TABLES = {name: table_name(name) for name in dict1}
assert len(set(TABLES.values())) == len(TABLES), "short table names collide"
for _t in TABLES.values():
    pgstore.KEYS[_t] = ["symbol", "date", "time"]  # so a re-run replaces instead of duplicating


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


def fetch_index(session, api_symbol: str, starttime: datetime):
    """One-row DataFrame for an index, or None if the call fails or the data is empty."""
    try:
        response = session.get(API_URL.format(symbol=quote(api_symbol)), headers=HEADERS, timeout=20)
        response.raise_for_status()
        data = response.json()['data']
        first = data['data'][0]
        adu = data['aduCount']
    except (requests.exceptions.RequestException, ValueError, KeyError, IndexError, TypeError) as e:
        print(f"  failed for {api_symbol}: {e}")
        return None
    if first.get('priority') != 1:
        print(f"  warning: first row for {api_symbol} is '{first.get('symbol')}', not the index row")
    row = dict(first)
    row['advances'] = adu.get('advances')
    row['declines'] = adu.get('declines')
    df = pd.DataFrame([row]).reindex(columns=COLUMNS)
    df['Date'] = starttime.strftime('%Y-%m-%d')
    df['Time'] = starttime.strftime('%H:%M')
    return df


if __name__ == "__main__":
    starttime = datetime.now()
    print("\n****************** Script run started at ...", starttime)
    session = make_session()
    saved, failed = 0, []
    try:
        for name, api_symbol in dict1.items():
            df = fetch_index(session, api_symbol, starttime)
            if df is None or df.empty:
                failed.append(name)
                continue
            pgstore.save(df, TABLES[name])
            saved += 1
            row = df.iloc[0]
            print(f"{TABLES[name]:<16} {row['symbol']:<30} {row['lastPrice']:>10} {row['pChange']:>6}%  "
                  f"adv {row['advances']} / dec {row['declines']}")
            time.sleep(0.3)  # be gentle with NSE
    finally:
        session.close()

    print(f"Saved {saved} of {len(dict1)} indices. Failed: {failed if failed else 'none'}")
    print(f"The time taken to complete the task is {datetime.now() - starttime}")
