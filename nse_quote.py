"""Fetch NSE equity quotes.  Usage: python3 nse_quote.py TCS INFY SBIN"""
import sys
import time

import pandas as pd
import requests

URL = "https://www.nseindia.in/api/NextApi/apiClient/GetQuoteApi"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.5",
}
DELAY_SECONDS = 2  # pause between symbols; keep request volume low


class Blocked(Exception):
    """NSE refused the request (403/429). Retrying right away does not help."""


def fetch_quote(session: requests.Session, symbol: str) -> dict:
    params = {"functionName": "getSymbolData", "marketType": "N",
              "series": "EQ", "symbol": symbol}  # requests encodes M&M etc.
    resp = session.get(URL, params=params, timeout=15)
    if resp.status_code in (403, 429):
        raise Blocked(f"HTTP {resp.status_code} for {symbol}")
    resp.raise_for_status()
    return parse_quote(symbol, resp.json())


def parse_quote(symbol: str, payload: dict) -> dict:
    data = (payload.get("equityResponse") or [{}])[0]
    meta, book, trade = (data.get(k) or {} for k in ("metaData", "orderBook", "tradeInfo"))
    return {
        "symbol": symbol,
        "dayHigh": meta.get("dayHigh"),
        "change": meta.get("change"),
        "pChange": meta.get("pChange"),
        "previousClose": meta.get("previousClose"),
        "averagePrice": meta.get("averagePrice"),
        "totalBuyQuantity": book.get("totalBuyQuantity"),
        "totalSellQuantity": book.get("totalSellQuantity"),
        "totalTradedVolume": trade.get("totalTradedVolume"),
        "totalTradedValue": trade.get("totalTradedValue"),
    }


def main(symbols: list) -> pd.DataFrame:
    rows = []
    with requests.Session() as session:
        session.headers.update(HEADERS)
        for i, symbol in enumerate(symbols):
            if i:
                time.sleep(DELAY_SECONDS)
            try:
                rows.append(fetch_quote(session, symbol))
            except Blocked as e:
                print(f"{e}: NSE is refusing requests. Stopping; try again later.")
                break
            except (requests.RequestException, ValueError) as e:
                print(f"Failed for {symbol}: {e}")
    return pd.DataFrame(rows)


if __name__ == "__main__":
    df = main([s.upper() for s in sys.argv[1:]] or ["TCS"])
    print(df.to_string(index=False) if not df.empty else "No data received")
