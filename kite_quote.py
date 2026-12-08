"""Equity + nearest futures quotes from Zerodha Kite Connect.

One-time:   pip3 install kiteconnect
            export KITE_API_KEY=...  KITE_API_SECRET=...
Each day:   python3 kite_quote.py login          (log in, paste request_token)
Then:       python3 kite_quote.py TCS INFY SBIN
"""
import json
import os
import sys
from datetime import date, datetime

import pandas as pd

# Kept outside the repo so it can never be committed
TOKEN_FILE = os.path.expanduser("~/.kite_token.json")


def get_kite():
    from kiteconnect import KiteConnect
    return KiteConnect(api_key=os.environ["KITE_API_KEY"])


def login() -> None:
    kite = get_kite()
    print("Open this URL, log in, then copy request_token from the redirected address:")
    print(kite.login_url())
    request_token = input("request_token: ").strip()
    data = kite.generate_session(request_token, api_secret=os.environ["KITE_API_SECRET"])
    fd = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"access_token": data["access_token"]}, f)
    print("Logged in")


def nearest_futures(instruments: list, symbols: list, today: date) -> dict:
    """symbol -> trading symbol of its nearest unexpired futures contract."""
    best = {}
    for i in instruments:
        name = i["name"]
        if i["instrument_type"] != "FUT" or name not in symbols or i["expiry"] < today:
            continue
        if name not in best or i["expiry"] < best[name]["expiry"]:
            best[name] = i
    return {name: i["tradingsymbol"] for name, i in best.items()}


def build_rows(symbols: list, futures: dict, quotes: dict, now: datetime) -> pd.DataFrame:
    rows = []
    for s in symbols:
        eq = quotes.get(f"NSE:{s}")
        if not eq:
            print(f"No quote for {s}")
            continue
        fu = quotes.get(f"NFO:{futures.get(s)}") or {}
        prev = eq["ohlc"]["close"]
        fu_prev = (fu.get("ohlc") or {}).get("close")
        ltp, fu_ltp = eq["last_price"], fu.get("last_price")
        rows.append({
            "Stock": s, "Date": now.strftime("%Y-%m-%d"), "Time": now.strftime("%H:%M:%S"),
            "Ltp_eq": ltp,
            "PrChg_eq": round(ltp - prev, 2),
            "%Prchg_eq": round((ltp - prev) * 100 / prev, 2) if prev else None,
            "High_eq": eq["ohlc"]["high"], "Vwap_eq": eq.get("average_price"),
            "Tbuy_eq": eq.get("buy_quantity"), "Tsell_eq": eq.get("sell_quantity"),
            "Tvol_eq": eq.get("volume"),
            "Ltp_fu": fu_ltp,
            "PrChg_fu": round(fu_ltp - fu_prev, 2) if fu_ltp and fu_prev else None,
            "Tbuy_fu": fu.get("buy_quantity"), "Tsell_fu": fu.get("sell_quantity"),
            "Tvol_fu": fu.get("volume"), "fuOI": fu.get("oi"),
        })
    return pd.DataFrame(rows)


def main(symbols: list) -> pd.DataFrame:
    kite = get_kite()
    with open(TOKEN_FILE) as f:
        kite.set_access_token(json.load(f)["access_token"])
    futures = nearest_futures(kite.instruments("NFO"), symbols, date.today())
    keys = [f"NSE:{s}" for s in symbols] + [f"NFO:{t}" for t in futures.values()]
    quotes = {}
    for i in range(0, len(keys), 500):  # quote() takes up to 500 instruments
        quotes.update(kite.quote(keys[i:i + 500]))
    return build_rows(symbols, futures, quotes, datetime.now())


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["login"]:
        login()
    else:
        df = main([a.upper() for a in args] or ["TCS"])
        print(df.to_string(index=False) if not df.empty else "No data received")
