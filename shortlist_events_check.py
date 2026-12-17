"""Check the latest hourly shortlist (written by hrly_fno_nonfno_shortlist.py) against NSE events.

Endpoints come from NseApi_all.md. For every shortlisted stock it reports:

  Deals
    BulkBlock     bulk/block deals in the last --deal-days days  (GetQuoteApi getHistoricalBulkAndBlockData)
    ShortSell     short-selling on the latest reported day        (snapshot-capital-market-largedeal)
  Today's market activity (one call each, whole market)
    TopMover      in NSE's top-20 gainers/losers                  (live-analysis-variations)
    BandHit       hit its upper/lower price band                  (live-analysis-price-band-hitter)
    VolGainer     in the volume gainers list (x 1-week avg)       (live-analysis-volume-gainers)
    52W           made a new 52-week high/low today               (live-analysis-data-52week{high,low}stock)
    ActiveFut     in most-active stock futures by vol/value/OI    (snapshot-derivatives-equity futures / oi)
    OISpurt       F&O open-interest change vs previous day        (live-analysis-oi-spurts-underlyings)
    ActiveUndl    rank in most-active F&O underlyings (turnover)  (live-analysis-most-active-underlying)
  Surveillance
    Surveillance  ASM long/short term, GSM stage, price-band change (reportASM, reportGSM, eqsurvactions)
  Corporate (one call per stock)
    Upcoming      board meetings / events from today on           (getCorpBoardMeeting + getCorpEventCalender)
    RecentMtg     board meetings in the last --recent-days days   (getCorpBoardMeeting + getCorpEventCalender)
    CorpAction    ex-dates (dividend, split, bonus...) from --recent-days ago onwards (getCorpAction)
    Announce      announcements in the last --ann-days days       (getCorporateAnnouncement)
    Insider       insider-trading (PIT) filings in the last --recent-days days (getInsiderTrading)

It only reads the shortlist CSVs; it does not change hrly_fno_nonfno_shortlist.py or any table.

Usage:
  python3 shortlist_events_check.py                 # latest shortlisted_fno / shortlisted_allmarket_nonfno CSVs
  python3 shortlist_events_check.py --top 10        # only the top 10 rows of each shortlist
  python3 shortlist_events_check.py --symbols SBIN,INFY   # check given symbols instead of the shortlist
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
API = f"{BASE}/api"
QUOTE = f"{API}/NextApi/apiClient/GetQuoteApi?functionName="
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": f"{BASE}/",
}
SHORTLIST_DIR = os.path.join(os.path.expanduser("~"), "shortlist", "hourly")
INDICES = ["fno", "allmarket_nonfno"]
FLAGS = ["BulkBlock", "ShortSell", "TopMover", "BandHit", "VolGainer", "52W", "ActiveFut", "OISpurt",
         "ActiveUndl", "Surveillance", "Upcoming", "RecentMtg", "CorpAction", "Announce", "Insider"]


# ---------------------------------------------------------------- helpers
def nse_session():
    s = requests.Session()
    s.headers.update(HEADERS)
    s.get(f"{BASE}/", timeout=15)          # sets the cookies the API calls need
    return s


def get_json(s, url, tries=3):
    for i in range(tries):
        try:
            r = s.get(url, timeout=25)
            if r.status_code == 200:
                return r.json()
        except (requests.RequestException, ValueError):
            pass
        time.sleep(1 + i)
    return None


def as_list(x):
    return x if isinstance(x, list) else []


def parse_date(text, fmts=("%d-%b-%Y", "%d-%b-%Y %H:%M:%S", "%d-%m-%Y", "%d-%B-%Y")):
    text = (text or "").strip()
    for f in fmts:
        try:
            return datetime.strptime(text, f).date()
        except ValueError:
            pass
    return None


def num(x):
    try:
        return float(str(x).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def latest_shortlists(folder, top, extra=()):
    """Latest shortlist CSV per index: List, Stock, dly_RTO, prchg% plus any `extra` columns that exist."""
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
        frames.append(df[["List", "Stock", "dly_RTO", "prchg%"] + [c for c in extra if c in df.columns]])
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


# ---------------------------------------------------------------- market-wide lookups (one call each)
def market_lookups(s):
    """Returns {flag: {symbol: text}} for every whole-market list."""
    out = {f: {} for f in FLAGS}

    def add(flag, sym, text):
        if sym:
            out[flag][sym] = (out[flag][sym] + "; " + text) if sym in out[flag] else text

    # short selling (bulk/block come from the per-stock history)
    d = get_json(s, f"{API}/snapshot-capital-market-largedeal") or {}
    for x in as_list(d.get("SHORT_DEALS_DATA")):
        add("ShortSell", x.get("symbol"), f"{int(num(x.get('qty')) or 0):,} sh on {x.get('date')}")

    # top gainers / losers (NSE's top-20 lists: all securities and F&O securities)
    for kind, word in (("gainers", "gainer"), ("loosers", "loser")):
        d = get_json(s, f"{API}/live-analysis-variations?index={kind}") or {}
        for group, label in (("allSec", "all"), ("FOSec", "F&O")):
            for rank, x in enumerate(as_list((d.get(group) or {}).get("data")), 1):
                add("TopMover", x.get("symbol"), f"top {word} #{rank} ({label}) {num(x.get('net_price')) or 0:+.2f}%")

    # price band hitters
    d = get_json(s, f"{API}/live-analysis-price-band-hitter") or {}
    for side in ("upper", "lower"):
        for x in as_list(((d.get(side) or {}).get("AllSec") or {}).get("data")):
            add("BandHit", x.get("symbol"), f"{side} band {x.get('priceBand')}% ({str(x.get('pChange')).strip()}%)")

    # volume gainers
    d = get_json(s, f"{API}/live-analysis-volume-gainers") or {}
    for x in as_list(d.get("data")):
        add("VolGainer", x.get("symbol"),
            # week1volChange is already a multiple of the 1-week average volume (not a %)
            f"vol {x.get('volume')} = {num(x.get('week1volChange')):.1f}x 1-wk avg" if num(x.get("week1volChange")) is not None else f"vol {x.get('volume')}")

    # new 52-week high / low today
    for kind, label in (("high", "new 52W HIGH"), ("low", "new 52W LOW")):
        d = get_json(s, f"{API}/live-analysis-data-52week{kind}stock") or {}
        for x in as_list(d.get("data")):
            add("52W", x.get("symbol"), f"{label} {x.get('new52WHL')} (prev {x.get('prev52WHL')} on {x.get('prevHLDate')})")

    # most active stock futures by volume / value / open interest
    for index in ("futures", "oi"):
        d = get_json(s, f"{API}/snapshot-derivatives-equity?index={index}") or {}
        for key in ("volume", "value"):
            label = "OI" if index == "oi" else ("Vol" if key == "volume" else "Val")
            if index == "oi" and key == "value":
                continue
            # rank stocks, not contracts: one stock can appear once per expiry, keep its best rank
            stocks = list(dict.fromkeys(x.get("underlying") for x in as_list((d.get(key) or {}).get("data"))
                                        if x.get("instrumentType") == "FUTSTK"))
            for rank, sym in enumerate(stocks, 1):
                add("ActiveFut", sym, f"{label}#{rank}")

    # OI spurts (F&O underlyings, change vs previous day)
    d = get_json(s, f"{API}/live-analysis-oi-spurts-underlyings") or {}
    rows = sorted(as_list(d.get("data")), key=lambda x: -(num(x.get("avgInOI")) or 0))
    for rank, x in enumerate(rows, 1):
        pct = num(x.get("avgInOI"))
        if pct is not None:
            add("OISpurt", x.get("symbol"), f"OI {pct:+.1f}% (rank {rank}/{len(rows)}, OI {x.get('latestOI'):,})")

    # most active F&O underlyings by total turnover
    d = get_json(s, f"{API}/live-analysis-most-active-underlying") or {}
    rows = sorted(as_list(d.get("data")), key=lambda x: -(num(x.get("totTurnover")) or 0))
    for rank, x in enumerate(rows, 1):
        if rank <= 50:
            add("ActiveUndl", x.get("symbol"), f"#{rank} of {len(rows)} by F&O turnover")

    # surveillance
    d = get_json(s, f"{API}/reportASM") or {}
    for term in ("longterm", "shortterm"):
        for x in as_list((d.get(term) or {}).get("data")):
            add("Surveillance", x.get("symbol"), x.get("survDesc") or f"ASM {term} {x.get('asmSurvIndicator')}")
    for x in as_list(get_json(s, f"{API}/reportGSM")):
        add("Surveillance", x.get("symbol"), f"GSM stage {x.get('gsmStage')}: {x.get('survDesc')}")
    for x in as_list(get_json(s, f"{API}/eqsurvactions")):
        add("Surveillance", x.get("symbol"),
            f"price band {x.get('fromPriceBand')}% -> {x.get('toPriceBand')}% from {x.get('effectiveDate')}")
    return out


# ---------------------------------------------------------------- per-stock lookups
def short_purpose(text, n=110):
    text = (text or "").strip()
    low = text.lower()
    cut = max(low.find("consider"), low.find("inter-alia"))
    return text[cut:cut + n] if cut > 0 else text[:n]


ROUND_TRIP_PCT = 10      # a client who bought and sold within 10% of the same quantity that day = intraday trader


def summarize_deals(deals):
    """Per day: clients holding a real position after the day (net qty, avg price), plus how many
    clients only traded in and out (bought and sold ~the same quantity, typical of intraday/HFT desks)."""
    per = {}   # (date, type, client) -> [buy_qty, buy_value, sell_qty, sell_value]
    for x in deals:
        qty, price = num(x.get("bdQtyTrd")) or 0, num(x.get("bdTpWatp")) or 0
        k = (x.get("bdDtDate"), x.get("type"), x.get("bdClientName"))
        v = per.setdefault(k, [0, 0, 0, 0])
        if str(x.get("bdBuySell")).upper().startswith("B"):
            v[0] += qty; v[1] += qty * price
        else:
            v[2] += qty; v[3] += qty * price
    days = {}
    for (day, kind, client), (bq, bv, sq, sv) in per.items():
        d = days.setdefault(day, {"real": [], "round": 0})
        net = bq - sq
        if bq and sq and abs(net) <= max(bq, sq) * ROUND_TRIP_PCT / 100:
            d["round"] += 1
            continue
        side, avg = ("BUY", bv / bq) if net > 0 else ("SELL", sv / sq)
        d["real"].append((abs(net), f"{kind} {side} {abs(net):,.0f} @ {avg:.2f} ({client})"))
    parts = []
    for day in sorted(days, key=lambda t: parse_date(t) or date.min, reverse=True):
        d = days[day]
        txt = ", ".join(t for _, t in sorted(d["real"], reverse=True))
        if d["round"]:
            txt += (", " if txt else "") + f"{d['round']} round-trip trader(s)"
        parts.append(f"{day}: {txt}")
    return " | ".join(parts)


def stock_lookups(s, sym, today, a):
    q = quote(sym)
    res = {}

    # bulk / block deal history
    frm, to = (today - timedelta(days=a.deal_days)).strftime("%d-%m-%Y"), today.strftime("%d-%m-%Y")
    deals = as_list(get_json(s, f"{QUOTE}getHistoricalBulkAndBlockData&symbol={q}&fromDate={frm}&toDate={to}"))
    res["BulkBlock"] = summarize_deals(deals)

    # board meetings + event calendar -> upcoming / recent, one entry per date
    meetings = {}
    for x in as_list(get_json(s, f"{QUOTE}getCorpBoardMeeting&symbol={q}&marketApiType=equities&type=W&noOfRecords=6")):
        d = parse_date(x.get("bm_date"))
        if d:
            meetings.setdefault(d, short_purpose(x.get("bm_desc") or x.get("bm_purpose")))
    for x in as_list(get_json(s, f"{QUOTE}getCorpEventCalender&symbol={q}&noOfRecords=6&marketApiType=equities")):
        d = parse_date(x.get("bm_date"))
        if d:
            meetings.setdefault(d, (x.get("bm_desc") or "") + (" - " + short_purpose(x.get("bm_purpose"), 80)
                                                                if x.get("bm_purpose") else ""))
    res["Upcoming"] = "; ".join(f"{d:%d-%b-%Y}: {t}" for d, t in sorted(meetings.items()) if d >= today)
    res["RecentMtg"] = "; ".join(f"{d:%d-%b-%Y}: {t}" for d, t in sorted(meetings.items(), reverse=True)
                                 if today - timedelta(days=a.recent_days) <= d < today)

    # corporate actions (ex-dates)
    acts = []
    for x in as_list(get_json(s, f"{QUOTE}getCorpAction&symbol={q}&type=W&marketApiType=equities")):
        d = parse_date(x.get("exDate"))
        if d and d >= today - timedelta(days=a.recent_days):
            acts.append((d, f"{x.get('subject')} (ex {d:%d-%b-%Y}{', UPCOMING' if d >= today else ''})"))
    res["CorpAction"] = "; ".join(t for _, t in sorted(acts, reverse=True))

    # announcements
    anns = []
    for x in as_list(get_json(s, f"{QUOTE}getCorporateAnnouncement&symbol={q}&marketApiType=equities&noOfRecords=8")):
        d = parse_date(x.get("an_dt"))
        if d and d >= today - timedelta(days=a.ann_days):
            text = (x.get("attchmntText") or "").strip()
            anns.append(f"{x.get('an_dt')} {x.get('desc')}" + (f" - {text[:100]}" if text else ""))
    res["Announce"] = " | ".join(anns)

    # insider trading (PIT) filings
    ins = []
    for x in as_list(get_json(s, f"{QUOTE}getInsiderTrading&symbol={q}&marketApiType=equities")):
        d = parse_date(x.get("broadcastDateTime"))
        if d and d >= today - timedelta(days=a.recent_days):
            ins.append(d)
    res["Insider"] = f"{len(ins)} filing(s), latest {max(ins):%d-%b-%Y}" if ins else ""
    return res


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=SHORTLIST_DIR, help="folder with the shortlisted_*.csv files")
    ap.add_argument("--top", type=int, default=0, help="only the top N stocks of each shortlist (0 = all)")
    ap.add_argument("--symbols", help="comma-separated symbols to check instead of the shortlist")
    ap.add_argument("--deal-days", type=int, default=7, help="bulk/block deal look-back in days (default 7)")
    ap.add_argument("--recent-days", type=int, default=30,
                    help="look-back for past meetings, corporate actions and insider filings (default 30)")
    ap.add_argument("--ann-days", type=int, default=2, help="announcement look-back in days (default 2)")
    ap.add_argument("--csv", help="also save the result to this CSV file")
    a = ap.parse_args()

    if a.symbols:
        shortlist = pd.DataFrame({"List": "given", "Stock": [x.strip().upper() for x in a.symbols.split(",") if x.strip()],
                                  "dly_RTO": None, "prchg%": None})
    else:
        shortlist = latest_shortlists(a.dir, a.top)
    if shortlist.empty:
        return
    today = date.today()
    s = nse_session()
    market = market_lookups(s)

    rows = []
    for _, r in shortlist.iterrows():
        sym = r["Stock"]
        per = stock_lookups(s, sym, today, a)
        row = r.to_dict()
        for f in FLAGS:
            row[f] = per.get(f) or market[f].get(sym, "")
        rows.append(row)
        time.sleep(0.2)
    out = pd.DataFrame(rows)

    print(f"\nChecked {today:%d-%b-%Y} {datetime.now():%H:%M}. Look-back: deals {a.deal_days}d, "
          f"announcements {a.ann_days}d, meetings/actions/insider {a.recent_days}d.\n")
    hit = out[(out[FLAGS] != "").any(axis=1)]
    for _, r in hit.iterrows():
        extra = f"  dly_RTO {r['dly_RTO']}  prchg {r['prchg%']}%" if pd.notna(r["dly_RTO"]) else ""
        print(f"[{r['List']}] {r['Stock']}{extra}")
        for f in FLAGS:
            if r[f]:
                print(f"    {f:12}: {r[f]}")
    quiet = out.loc[~out.index.isin(hit.index), "Stock"].tolist()
    print(f"\n{len(hit)} of {len(out)} stocks have at least one event.")
    if quiet:
        print("No event: " + ", ".join(quiet))
    if a.csv:
        out.to_csv(a.csv, index=False)
        print(f"Saved {a.csv}")


if __name__ == "__main__":
    main()
