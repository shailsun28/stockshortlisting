"""Equity + nearest stock-future snapshot for the F&O stocks, every 2 minutes.

NSE calls per stock: getSymbolData, getSymbolDerivativesData, getTradeInfoDerivative
(plus one home-page visit per run for cookies, not one per stock).

Tables : eq_fu_buysell_qty  every stock in NiftyStocks/fno   (Time = HH:MM:SS at fetch)
         niftybank          the stocks in NiftyStocks/niftybank, from the same responses
                            (Time = HH:MM of the run, as nb_funeq_permin.py writes it)
The bank stocks are fetched once and fill both tables, so NSE is not asked twice in
the same minute. nb_funeq_permin.py fills niftybank on the odd minutes with the
functions below.
"""
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import pgstore  # PostgreSQL 'marketdata' tables
from config import BASE_DIR  # machine-specific paths, see config.py

MAIN_URL = "https://www.nseindia.com"
API = MAIN_URL + "/api/NextApi/apiClient/GetQuoteApi?functionName="
EQ_URL = API + "getSymbolData&marketType=N&series=EQ&symbol={sym}"
FNO_URL = API + "getSymbolDerivativesData&symbol={sym}"
TRADE_URL = API + "getTradeInfoDerivative&symbol={sym}&identifier={ident}"

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
                  'Chrome/91.0.4472.124 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
}
MAX_WORKERS = 10

FNO_TABLE, FNO_LIST = "eq_fu_buysell_qty", "fno"
BANK_TABLE, BANK_LIST = "niftybank", "niftybank"

FNO_COLS = ["Stock", "Date", "Time", "Tbuy_eq", "Tsell_eq",
            "Tvalue_eq", "Tvol_eq", "High_eq", "PrChg_eq", "%Prchg_eq", "Ltp_eq", "Vwap_eq", "Ltp_fu",
            'PrChg_fu', '%Prchg_fu', 'Tsell_fu', 'Tbuy_fu', 'Tvol_fu', 'Tvalue_fu', 'fuOI']
BANK_COLS = FNO_COLS[:3] + ["fetch_time"] + FNO_COLS[3:]


def read_list(name):
    """Stock symbols from NiftyStocks/<name>, blank lines skipped."""
    with open(os.path.join(BASE_DIR, "NiftyStocks", name)) as f:
        return [line.strip() for line in f if line.strip()]


def make_session():
    """One session per run: the home page is visited once for NSE's cookies."""
    session = requests.Session()
    retry = Retry(total=2, backoff_factor=1,
                  status_forcelist=[429, 500, 502, 503, 504], allowed_methods=["GET"])
    adapter = HTTPAdapter(max_retries=retry, pool_maxsize=MAX_WORKERS)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.get(MAIN_URL, headers=HEADERS, timeout=15)
    time.sleep(1)
    return session


def fetch_raw(session, stock):
    """(fetched_at, equity json, nearest future's trade json) or None on failure."""
    fetched_at = datetime.now()
    sym = stock.replace('&', '%26')
    headers = dict(HEADERS, Referer=f'{MAIN_URL}/get-quotes/equity?symbol={sym}')
    try:
        resp = session.get(EQ_URL.format(sym=sym), headers=headers, timeout=20)
        resp.raise_for_status()
        eq = resp.json()
        resp = session.get(FNO_URL.format(sym=sym), headers=headers, timeout=20)
        resp.raise_for_status()
        fno = resp.json()

        # Nearest contract that has not expired yet. Matching on the calendar month
        # broke in the days after month-end expiry (no contract left for that month).
        today = fetched_at.date()
        upcoming = sorted(
            (item for item in fno.get('data') or []
             if item.get('instrumentType') == 'FUTSTK'
             and datetime.strptime(item['expiryDate'], '%d-%b-%Y').date() >= today),
            key=lambda item: datetime.strptime(item['expiryDate'], '%d-%b-%Y'),
        )
        if not upcoming:
            print(f"No live stock future for {stock}")
            return None
        ident = upcoming[0]['identifier'].replace('&', '%26')
        resp = session.get(TRADE_URL.format(sym=sym, ident=ident), headers=headers, timeout=20)
        resp.raise_for_status()
        return fetched_at, eq, resp.json()
    except (requests.exceptions.RequestException, ValueError, KeyError, TypeError) as e:
        print(f"An error occurred for {stock}: {e}")
        return None


def fetch_all(stocks):
    """{stock: (fetched_at, eq, fut)} for every stock that answered."""
    with make_session() as session, ThreadPoolExecutor(MAX_WORKERS) as pool:
        got = pool.map(lambda s: (s, fetch_raw(session, s)), stocks)
        return {s: r for s, r in got if r}


def _first(js, key):
    return (js.get(key) or [{}])[0] or {}


def _part(d, key):
    return d.get(key) or {}


def common_fields(eq, fut):
    """The fields both tables share: (equity part, future part, before Ltp_eq, after Ltp_eq)."""
    e, f = _first(eq, 'equityResponse'), _first(fut, 'derivateResponse')
    return e, f, [
        _part(e, 'orderBook').get('totalBuyQuantity'),
        _part(e, 'orderBook').get('totalSellQuantity'),
        _part(e, 'tradeInfo').get('totalTradedValue'),
        _part(e, 'tradeInfo').get('totalTradedVolume'),
        _part(e, 'metaData').get('dayHigh'),
        _part(e, 'metaData').get('change'),
        _part(e, 'metaData').get('pChange'),
    ], [
        _part(e, 'metaData').get('averagePrice'),
        _part(f, 'metaData').get('last'),
        _part(f, 'metaData').get('change'),
        _part(f, 'metaData').get('perchange'),
        _part(f, 'orderBook').get('totalSellQuantity'),
        _part(f, 'orderBook').get('totalBuyQuantity'),
        _part(f, 'tradeInfo').get('totalTradedVolume'),
        _part(f, 'tradeInfo').get('totalTradedValue'),
        _part(f, 'tradeInfo').get('openinterest'),
    ]


def fno_row(stock, fetched_at, eq, fut):
    """eq_fu_buysell_qty row, as this script has always stored it
    (Ltp_eq holds metaData.previousClose, unchanged so the table's history stays comparable)."""
    e, _, before, after = common_fields(eq, fut)
    return [stock, fetched_at.strftime('%Y-%m-%d'), fetched_at.strftime('%H:%M:%S'),
            *before, _part(e, 'metaData').get('previousClose'), *after]


def bank_row(stock, run_start, eq, fut):
    """niftybank row, as nb_funeq_permin.py has always stored it
    (Time = run minute, fetch_time = NSE's future timestamp, Ltp_eq = live last price)."""
    e, f, before, after = common_fields(eq, fut)
    parts = str(f.get('lastUpdateTime') or '').split()
    fetch_time = parts[1] if len(parts) > 1 else None
    return [stock, run_start.strftime('%Y-%m-%d'), run_start.strftime('%H:%M'), fetch_time,
            *before, _part(e, 'tradeInfo').get('lastPrice'), *after]


def save_fno(results, stocks):
    rows = [fno_row(s, *results[s]) for s in stocks if s in results]
    df = pd.DataFrame(rows, columns=FNO_COLS).drop_duplicates(subset=['Stock', 'Date', 'Time'])
    if df.empty:
        print(f"Nothing to save to {FNO_TABLE}")
        return
    pgstore.save(df, FNO_TABLE)
    print(f"Saved {len(df)} of {len(stocks)} stocks to {FNO_TABLE}")


def save_banks(results, banks, run_start):
    rows = [bank_row(s, run_start, *results[s][1:]) for s in banks if s in results]
    df = pd.DataFrame(rows, columns=BANK_COLS)
    if df.empty:
        print(f"Nothing to save to {BANK_TABLE}")
        return
    df['%Prchg_fu'] = pd.to_numeric(df['%Prchg_fu'], errors='coerce').astype(float).round(2)
    df = df.drop_duplicates(subset=['Stock', 'Date', 'Time'])
    pgstore.save(df, BANK_TABLE)
    print(f"Saved {len(df)} of {len(banks)} stocks to {BANK_TABLE}")


def print_elapsed(starttime):
    elapsed = (datetime.now() - starttime).total_seconds()
    print(f"The time taken to complete the task is {int(elapsed // 60)}:{int(elapsed % 60):02d}."
          f"{int((elapsed % 1) * 1000):03d}")


if __name__ == "__main__":
    starttime = datetime.now()
    print(f"* Task started at {starttime} *****")
    fno = read_list(FNO_LIST)
    banks = read_list(BANK_LIST)
    # Banks first, so their niftybank rows are as close to the run minute as possible
    order = banks + [s for s in fno if s not in banks]
    results = fetch_all(order)
    save_fno(results, fno)
    save_banks(results, banks, starttime)
    print(f"***** Script completed successfully: {len(results)} of {len(order)} stocks *****")
    print_elapsed(starttime)
