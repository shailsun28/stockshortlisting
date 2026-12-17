"""Check the latest hourly shortlist (written by hrly_fno_nonfno_shortlist.py) against NSE events.

For every shortlisted stock it reports:
  - Bulk / Block / Short-selling deals   (snapshot-capital-market-largedeal; NSE shows the latest trading day)
  - Most-active futures by volume/value  (snapshot-derivatives-equity?index=futures)
  - Board meetings, upcoming and recent  (GetQuoteApi getCorpBoardMeeting)

It only reads the shortlist CSVs; it does not change hrly_fno_nonfno_shortlist.py or any table.

Usage:
  python3 shortlist_events_check.py                 # latest shortlisted_fno / shortlisted_allmarket_nonfno CSVs
  python3 shortlist_events_check.py --top 10        # only the top 10 rows of each shortlist
  python3 shortlist_events_check.py --csv out.csv   # also save the result
"""
import argparse
import glob
import os
import time
from datetime import date, datetime, timedelta
from urllib.parse import quote

import pandas as pd
import requests

BASE = "https://www.nseindia.in"
LARGEDEAL_URL = f"{BASE}/api/snapshot-capital-market-largedeal"
FUTURES_URL = f"{BASE}/api/snapshot-derivatives-equity?index=futures"
BOARD_URL = (f"{BASE}/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpBoardMeeting"
             "&symbol={symbol}&marketApiType=equities&type=W&noOfRecords=4")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": f"{BASE}/",
}
SHORTLIST_DIR = os.path.join(os.path.expanduser("~"), "shortlist", "hourly")
INDICES = ["fno", "allmarket_nonfno"]
RECENT_DAYS = 30          # a past board meeting within this many days is reported as "recent"


def nse_session():
    s = requests.Session()
    s.headers.update(HEADERS)
    s.get(f"{BASE}/", timeout=15)          # sets the cookies the API calls need
    return s


def get_json(s, url, tries=3):
    for i in range(tries):
        try:
            r = s.get(url, timeout=20)
            if r.status_code == 200:
                return r.json()
        except (requests.RequestException, ValueError):
            pass
        time.sleep(1 + i)
    return None


def latest_shortlists(folder, top):
    frames = []
    for idx in INDICES:
        files = sorted(glob.glob(os.path.join(folder, f"shortlisted_{idx}-*.csv")))
        if not files:
            print(f"No shortlist file for {idx} in {folder}")
            continue
        df = pd.read_csv(files[-1])
        if top:
            df = df.head(top)
        df.insert(0, "List", idx)
        print(f"{idx}: {len(df)} stocks from {os.path.basename(files[-1])}")
        frames.append(df[["List", "Stock", "dly_RTO", "prchg%"]])
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def deal_lookup(data):
    """symbol -> list of 'BUY 1,00,000 @ 105.9 (CLIENT)' per deal type."""
    out = {"BULK": {}, "BLOCK": {}, "SHORT": {}}
    as_on = (data or {}).get("as_on_date", "")
    for kind in out:
        for d in (data or {}).get(f"{kind}_DEALS_DATA") or []:
            sym = d.get("symbol")
            if kind == "SHORT":
                txt = f"qty {int(float(d.get('qty') or 0)):,}"
            else:
                txt = (f"{d.get('buySell')} {int(float(d.get('qty') or 0)):,} @ {d.get('watp')} "
                       f"({d.get('clientName')})")
            out[kind].setdefault(sym, []).append(txt)
    return out, as_on


def futures_lookup(data):
    """symbol -> 'Vol#3 / Val#5 (pChange%, OI)' for the stock futures in NSE's most-active lists."""
    ranks = {}
    for key, label in (("volume", "Vol"), ("value", "Val")):
        rows = ((data or {}).get(key) or {}).get("data") or []
        for rank, row in enumerate(rows, 1):
            if row.get("instrumentType") != "FUTSTK":
                continue
            r = ranks.setdefault(row["underlying"], {"pchg": row.get("pChange"), "oi": row.get("openInterest"),
                                                    "expiry": row.get("expiryDate")})
            r.setdefault(label, rank)
    return {sym: " / ".join(f"{k}#{v[k]}" for k in ("Vol", "Val") if k in v)
            + f" ({v['pchg']:+.2f}%, exp {v['expiry']})" for sym, v in ranks.items()}


def board_meetings(s, symbol, today):
    data = get_json(s, BOARD_URL.format(symbol=quote(symbol))) or []
    upcoming, recent = [], []
    for m in data if isinstance(data, list) else []:
        try:
            d = datetime.strptime(m.get("bm_date", ""), "%d-%b-%Y").date()
        except ValueError:
            continue
        purpose = (m.get("bm_desc") or m.get("bm_purpose") or "").strip()
        # keep the "to consider ..." part, which says what the meeting is about
        low = purpose.lower()
        cut = max(low.find("consider"), low.find("inter-alia"))
        short = purpose[cut:cut + 110] if cut > 0 else purpose[:110]
        txt = f"{d:%d-%b-%Y}: {short}"
        if d >= today:
            upcoming.append((d, txt))
        elif d >= today - timedelta(days=RECENT_DAYS):
            recent.append((d, txt))
    # NSE lists a meeting's intimation and outcome separately: keep one entry per date
    def one_per_date(items, newest_first):
        seen = {}
        for d, t in sorted(items, reverse=newest_first):
            seen.setdefault(d, t)
        return "; ".join(seen.values())
    up = one_per_date(upcoming, newest_first=False)
    rc = one_per_date(recent, newest_first=True)
    return up, rc


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=SHORTLIST_DIR, help="folder with the shortlisted_*.csv files")
    ap.add_argument("--top", type=int, default=0, help="only the top N stocks of each shortlist (0 = all)")
    ap.add_argument("--csv", help="also save the result to this CSV file")
    args = ap.parse_args()

    shortlist = latest_shortlists(args.dir, args.top)
    if shortlist.empty:
        return
    today = date.today()
    s = nse_session()

    deals, deals_date = deal_lookup(get_json(s, LARGEDEAL_URL))
    futs = futures_lookup(get_json(s, FUTURES_URL))

    rows = []
    for _, r in shortlist.iterrows():
        sym = r["Stock"]
        up, rc = board_meetings(s, sym, today)
        rows.append({
            **r.to_dict(),
            "BulkDeal": " | ".join(deals["BULK"].get(sym, [])),
            "BlockDeal": " | ".join(deals["BLOCK"].get(sym, [])),
            "ShortSell": " | ".join(deals["SHORT"].get(sym, [])),
            "ActiveFut": futs.get(sym, ""),
            "BoardMtg_Upcoming": up,
            "BoardMtg_Recent": rc,
        })
        time.sleep(0.3)
    out = pd.DataFrame(rows)

    print(f"\nLarge deals as on {deals_date}; most-active futures as of now; board meetings: upcoming "
          f"and the last {RECENT_DAYS} days.\n")
    flags = ["BulkDeal", "BlockDeal", "ShortSell", "ActiveFut", "BoardMtg_Upcoming", "BoardMtg_Recent"]
    hit = out[(out[flags] != "").any(axis=1)]
    with pd.option_context("display.max_colwidth", 140, "display.width", 250):
        for _, r in hit.iterrows():
            print(f"[{r['List']}] {r['Stock']}  dly_RTO {r['dly_RTO']}  prchg {r['prchg%']}%")
            for f in flags:
                if r[f]:
                    print(f"    {f:18}: {r[f]}")
    quiet = out.loc[~out.index.isin(hit.index), "Stock"].tolist()
    print(f"\n{len(hit)} of {len(out)} shortlisted stocks have at least one event.")
    if quiet:
        print("No event: " + ", ".join(quiet))
    if args.csv:
        out.to_csv(args.csv, index=False)
        print(f"Saved {args.csv}")


if __name__ == "__main__":
    main()
