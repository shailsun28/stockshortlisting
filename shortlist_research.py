"""One research report for the latest hourly shortlist: NSE checks + Moneycontrol research + a ranking score.

Runs the checks of shortlist_events_check.py (NSE) and mc_shortlist_check.py (Moneycontrol) for every
shortlisted stock, adds Positives / RedFlags / Events columns and a ranking score, prints a ranked
summary and saves everything to one CSV:
    ~/shortlist/hourly/research-YYYY-MM-DD-HH-MM.csv

RANKING SCORE (0-100, starts at 50). It is a fixed rule set to rank the list. It has NOT been
back-tested and is not a buy/sell signal: read the Positives / RedFlags and the details before acting.

  Analyst upside to mean target   >=20%: +15   10-20%: +10   0-10%: +5   below 0 (price above target): -10
                                  halved when fewer than 5 analysts cover the stock
  Analyst consensus               Buy +10, Outperform +7, Hold 0, Underperform -7, Sell -10
  MC Insights score (0-100)       (score - 50) / 5               -> -10 .. +10
  MC Essentials pass %            (pass% - 60) / 4, capped       -> -10 .. +10
  Latest broker call              BUY/ACCUMULATE/ADD +3, SELL/REDUCE -3
  Promoter holding qoq            > +0.5: +5     < -0.5: -5
  FII + DII holding qoq           > +1: +5       < -1: -5
  Bulk/block deals (7 days)       net buyers only +5, net sellers only -5
  Today: OI change and price      OI up >5% with price up (long build-up) +5, with price down (short build-up) -5
  Today: 52-week high / low       +5 / -5
  Today: NSE top gainer / loser   +3 / -3
  Today: traded value vs 10-day   pace-adjusted value >= 3x the 10-day average: price up +5, price down -5
  Surveillance (ASM/GSM/band cut) -15
  Promoter pledge                 >5%: -10      >20%: -15
  Negative latest ROE             -5
  Negative latest operating cash flow   -5 (normal for insurers / NBFCs: check before reading it as a flag)

VALUE / VOLUME MULTIPLES. Today's traded value (Tval, Rs cr) and volume (Tvol) from the shortlist CSV
are divided by the average daily value / volume of the last 5, 10 and 21 completed days (sma_vol table):
  Val_x5 / Val_x10 / Val_x21, Vol_x5 / Vol_x10 / Vol_x21   multiple of the average full day so far
  pace                                   375 / minutes traded (09:15 -> capTime), e.g. 6.25 at 10:15, 1.0 at 15:30
  Val_pace10 / Vol_pace10                x10 multiple scaled to a full day = today's pace vs a normal day
  VolLabel                               2x / 3x / 5x / 10x+ from Val_pace10
The pace assumes even trading through the day; real volume is heavier at the open and close, so early
runs (10:15, 11:15) overstate the pace somewhat. Not available with --symbols (no live Tval/Tvol).

Usage:
  python3 shortlist_research.py                     # latest shortlist, saves the CSV
  python3 shortlist_research.py --top 5             # top 5 of each shortlist
  python3 shortlist_research.py --symbols TCS,SBIN  # given NSE symbols
  python3 shortlist_research.py --details           # also print every NSE and Moneycontrol field per stock
  python3 shortlist_research.py --csv out.csv       # save to this file instead of the default
"""
import argparse
import json
import os
import re
import time
from datetime import date, datetime

import pandas as pd
import requests

from sqlalchemy import text

import mc_shortlist_check as mc
import shortlist_events_check as nse

OUT_DIR = nse.SHORTLIST_DIR
DAY_MINUTES = 375          # 09:15 -> 15:30


# ---------------------------------------------------------------- value / volume vs averages
def volume_multiples(shortlist):
    """{stock: {...multiples...}} using today's Tval/Tvol from the shortlist and sma_vol history."""
    if not {"Tval", "Tvol"} <= set(shortlist.columns):
        return {}
    from db_reader import ENGINE        # imported here so the rest works without the database
    q = text("""SELECT stock, date, vol, val_cr FROM (
                    SELECT *, row_number() OVER (PARTITION BY stock ORDER BY date DESC) AS rn
                    FROM sma_vol WHERE stock = ANY(:s) AND date < :today) t
                WHERE rn <= 21""")
    with ENGINE.connect() as c:
        h = pd.read_sql_query(q, c, params={"s": list(shortlist["Stock"]), "today": date.today().isoformat()})
    h = h.sort_values("date", ascending=False)
    out = {}
    for _, r in shortlist.iterrows():
        g = h[h["stock"] == r["Stock"]]
        if g.empty or pd.isna(r.get("Tval")):
            continue
        rec = {}
        for n in (5, 10, 21):
            val_avg, vol_avg = g["val_cr"].head(n).mean(), g["vol"].head(n).mean()
            rec[f"Val_x{n}"] = round(r["Tval"] / val_avg, 2) if val_avg else None
            rec[f"Vol_x{n}"] = round(r["Tvol"] / vol_avg, 2) if vol_avg else None
        try:
            hh, mm = map(int, str(r.get("capTime")).split(":")[:2])
            minutes = min(DAY_MINUTES, max(15, (hh * 60 + mm) - (9 * 60 + 15)))
        except (ValueError, TypeError):
            minutes = DAY_MINUTES
        rec["pace"] = round(DAY_MINUTES / minutes, 2)
        for k in ("Val", "Vol"):
            if rec.get(f"{k}_x10") is not None:
                rec[f"{k}_pace10"] = round(rec[f"{k}_x10"] * rec["pace"], 1)
        p = rec.get("Val_pace10") or 0
        rec["VolLabel"] = "10x+" if p >= 10 else "5x+" if p >= 5 else "3x+" if p >= 3 else "2x+" if p >= 2 else "<2x"
        out[r["Stock"]] = rec
    return out


# ---------------------------------------------------------------- data collection
def collect(shortlist, a):
    today = date.today()
    ns = nse.nse_session()
    market = nse.market_lookups(ns)
    ms = requests.Session()
    ms.headers.update(mc.HEADERS)
    cache = {}
    if os.path.exists(mc.MAP_FILE):
        with open(mc.MAP_FILE) as f:
            cache = json.load(f)

    try:
        vols = volume_multiples(shortlist)
    except Exception as e:
        print(f"  value/volume multiples skipped: {type(e).__name__}: {e}")
        vols = {}
    rows = []
    for i, r in shortlist.iterrows():
        sym = r["Stock"]
        print(f"  {i + 1}/{len(shortlist)} {sym}", flush=True)
        row = {"List": r["List"], "Stock": sym, "dly_RTO": r.get("dly_RTO"), "prchg%": r.get("prchg%"),
               "capTime": r.get("capTime"), "Tval": r.get("Tval"), "Tvol": r.get("Tvol")}
        row.update(vols.get(sym, {}))
        # NSE
        try:
            per = nse.stock_lookups(ns, sym, today, a)
        except Exception as e:
            per, row["note"] = {}, f"NSE {type(e).__name__}: {e}"
        for f in nse.FLAGS:
            row[f] = per.get(f) or market[f].get(sym, "")
        # Moneycontrol
        m = mc.resolve(ms, sym, cache)
        if not m:
            row["note"] = (row.get("note", "") + " not found on Moneycontrol").strip()
        else:
            sc = m["sc_id"]
            row.update({"mc_id": sc, "name": m.get("name")})
            parts = (lambda: mc.forecast(ms, sc), lambda: mc.insights(ms, sc), lambda: mc.essentials(ms, sc),
                     lambda: mc.swot(ms, sc), lambda: mc.vitals(ms, sc, m.get("url")),
                     lambda: mc.scanners(ms, sc, m.get("isin", "")), lambda: mc.broker(ms, sc, a.brokers),
                     lambda: mc.ratios_cash(ms, sc), lambda: mc.shareholding(ms, m.get("url")))
            for part in parts:
                try:
                    row.update(part())
                except Exception as e:
                    row["note"] = (row.get("note", "") + f" MC {type(e).__name__}: {e}").strip()
                time.sleep(0.15)
        rows.append(row)
    os.makedirs(os.path.dirname(mc.MAP_FILE), exist_ok=True)
    with open(mc.MAP_FILE, "w") as f:
        json.dump(cache, f, indent=1)
    return rows


# ---------------------------------------------------------------- scoring
def first_num(text):
    """'45.88 / 51.24' -> 45.88 ; '1,224 / 1,003' -> 1224."""
    m = re.search(r"-?[\d,]+(?:\.\d+)?", str(text or ""))
    return float(m.group().replace(",", "")) if m else None


def score_row(r):
    pts, pos, red, events = [], [], [], []

    def add(n, why, good=None):
        pts.append((n, why))
        if good is True:
            pos.append(why)
        elif good is False:
            red.append(why)

    # analysts
    up, analysts = r.get("upside%"), first_num(r.get("analysts"))
    if up is not None and not pd.isna(up):
        few = analysts is not None and analysts < 5
        n = 15 if up >= 20 else 10 if up >= 10 else 5 if up >= 0 else -10
        n = round(n / 2) if few else n
        add(n, f"{'price above analyst target' if up < 0 else 'upside'} {up:+.1f}%"
               + (f" (only {analysts:.0f} analyst{'s' if analysts != 1 else ''})" if few else ""),
            True if up >= 10 else (False if up < 0 else None))      # 0-10% upside: neutral
    rating = str(r.get("rating") or "").strip().lower()
    rmap = {"buy": 10, "outperform": 7, "hold": 0, "underperform": -7, "sell": -10}
    if rating in rmap:
        add(rmap[rating], f"consensus {r.get('rating')}", True if rmap[rating] > 0 else (False if rmap[rating] < 0 else None))
    sc = first_num(r.get("mc_score"))
    if sc is not None:
        add(round((sc - 50) / 5), f"MC score {sc:.0f}", True if sc >= 70 else (False if sc < 45 else None))
    ess = first_num(r.get("essentials"))
    if ess is not None:
        add(max(-10, min(10, round((ess - 60) / 4))), f"Essentials {ess:.0f}%",
            True if ess >= 75 else (False if ess < 50 else None))
    b = str(r.get("broker") or "")
    if b:
        latest = b.split(" | ")[0].upper()
        if re.search(r": (BUY|ACCUMULATE|ADD)\b", latest):
            add(3, "latest broker call BUY", None)
        elif re.search(r": (SELL|REDUCE)\b", latest):
            add(-3, "latest broker call SELL", False)

    # shareholding
    pq = r.get("Promoter_qoq")
    if pq is not None and not pd.isna(pq):
        if pq > 0.5:
            add(5, f"promoter holding +{pq:.2f} qoq", True)
        elif pq < -0.5:
            add(-5, f"promoter holding {pq:.2f} qoq", False)
    inst = sum(x for x in (r.get("FII_qoq"), r.get("DII_qoq")) if x is not None and not pd.isna(x))
    if inst > 1:
        add(5, f"FII+DII holding {inst:+.2f} qoq", True)
    elif inst < -1:
        add(-5, f"FII+DII holding {inst:+.2f} qoq", False)
    pledge = first_num(r.get("pledge%")) or 0
    if pledge > 20:
        add(-15, f"promoter pledge {pledge:.1f}%", False)
    elif pledge > 5:
        add(-10, f"promoter pledge {pledge:.1f}%", False)

    # deals: only clients holding a real position (round-trip traders are already left out)
    deals = str(r.get("BulkBlock") or "")
    buys, sells = len(re.findall(r"\b(?:BULK|BLOCK) BUY\b", deals)), len(re.findall(r"\b(?:BULK|BLOCK) SELL\b", deals))
    if buys and not sells:
        add(5, f"bulk/block net buying ({buys})", True)
    elif sells and not buys:
        add(-5, f"bulk/block net selling ({sells})", False)

    # today's market activity
    price = first_num(r.get("prchg%"))
    vp = r.get("Val_pace10")
    if vp is not None and not pd.isna(vp) and vp >= 3 and price:
        detail = f"value {r.get('Val_x10')}x 10-day avg (pace {vp}x) on price {price:+.2f}%"
        if price > 0:
            add(5, "high-volume up move: " + detail, True)
        else:
            add(-5, "high-volume selling: " + detail, False)
    oi = re.search(r"OI ([+-][\d.]+)%", str(r.get("OISpurt") or ""))
    if oi and price is not None and float(oi.group(1)) > 5:
        if price > 0:
            add(5, f"long build-up (OI {oi.group(1)}%, price {price:+.2f}%)", True)
        elif price < 0:
            add(-5, f"short build-up (OI {oi.group(1)}%, price {price:+.2f}%)", False)
    w52 = str(r.get("52W") or "")
    if "HIGH" in w52:
        add(5, "new 52-week high", True)
    elif "LOW" in w52:
        add(-5, "new 52-week low", False)
    tm = str(r.get("TopMover") or "")
    if "gainer" in tm:
        add(3, "NSE top gainer", True)
    elif "loser" in tm:
        add(-3, "NSE top loser", False)
    if r.get("Surveillance"):
        add(-15, f"surveillance: {str(r['Surveillance'])[:80]}", False)

    # fundamentals
    roe = first_num(r.get("ROE%"))
    if roe is not None and roe < 0:
        add(-5, f"negative ROE {roe}", False)
    ocf = first_num(r.get("CF_Operating"))
    if ocf is not None and ocf < 0:
        add(-5, f"negative operating cash flow {ocf:,.0f} cr", False)

    # events: information only, no points
    for col, label in (("Upcoming", "upcoming"), ("CorpAction", "corp action"), ("RecentMtg", "recent meeting")):
        if r.get(col):
            events.append(f"{label}: {str(r[col])[:120]}")
    if r.get("Insider"):
        events.append(f"insider filings: {r['Insider']}")

    score = max(0, min(100, 50 + sum(n for n, _ in pts)))
    return {"Score": score, "Positives": "; ".join(pos), "RedFlags": "; ".join(red), "Events": " | ".join(events),
            "ScoreDetail": ", ".join(f"{n:+d} {why}" for n, why in pts if n)}


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=OUT_DIR, help="folder with the shortlisted_*.csv files")
    ap.add_argument("--top", type=int, default=0, help="only the top N stocks of each shortlist (0 = all)")
    ap.add_argument("--symbols", help="comma-separated NSE symbols instead of the shortlist")
    ap.add_argument("--deal-days", type=int, default=7, help="bulk/block deal look-back in days (default 7)")
    ap.add_argument("--recent-days", type=int, default=30, help="look-back for meetings/actions/insider (default 30)")
    ap.add_argument("--ann-days", type=int, default=2, help="announcement look-back in days (default 2)")
    ap.add_argument("--brokers", type=int, default=3, help="latest broker calls to keep (default 3)")
    ap.add_argument("--details", action="store_true", help="also print every field per stock")
    ap.add_argument("--csv", help="output CSV (default ~/shortlist/hourly/research-<timestamp>.csv)")
    a = ap.parse_args()

    started = datetime.now()
    if a.symbols:
        shortlist = pd.DataFrame({"List": "given", "Stock": [x.strip().upper() for x in a.symbols.split(",") if x.strip()],
                                  "dly_RTO": None, "prchg%": None})
    else:
        shortlist = nse.latest_shortlists(a.dir, a.top, extra=("Tval", "Tvol", "capTime"))
    if shortlist.empty:
        return
    print("Collecting NSE and Moneycontrol data ...")
    rows = collect(shortlist.reset_index(drop=True), a)
    for r in rows:
        r.update(score_row(r))

    df = pd.DataFrame(rows).sort_values("Score", ascending=False)
    first = ["List", "Stock", "name", "Score", "Positives", "RedFlags", "Events", "ScoreDetail", "dly_RTO", "prchg%",
             "capTime", "VolLabel", "pace", "Val_pace10", "Vol_pace10", "Val_x5", "Val_x10", "Val_x21",
             "Vol_x5", "Vol_x10", "Vol_x21", "Tval", "Tvol",
             "ltp", "tgt_mean", "tgt_low", "tgt_high", "upside%", "rating", "analysts", "mc_score", "mc_insight",
             "essentials", "swot", "Promoter%", "Promoter_qoq", "FII%", "FII_qoq", "DII%", "DII_qoq", "pledge%"]
    df = df[[c for c in first if c in df] + [c for c in df.columns if c not in first]]

    out = a.csv or os.path.join(OUT_DIR, f"research-{started:%Y-%m-%d-%H-%M}.csv")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    df.to_csv(out, index=False)

    print(f"\nRanking ({started:%d-%b-%Y %H:%M}). Score is an untested rule set (see --help), not a buy/sell signal.\n")
    with pd.option_context("display.width", 250, "display.max_colwidth", 40):
        view = df[[c for c in ("Stock", "List", "Score", "prchg%", "VolLabel", "Val_x10", "Val_pace10", "ltp",
                               "tgt_mean", "upside%", "rating", "mc_score", "essentials") if c in df]]
        print(view.to_string(index=False))
    for _, r in df.iterrows():
        print(f"\n{r['Stock']}  score {r['Score']}  ({r['List']})")
        for col in ("Positives", "RedFlags", "Events"):
            if isinstance(r.get(col), str) and r[col]:
                print(f"    {col:10}: {r[col]}")
        if a.details:
            for col in df.columns[len(first):]:
                v = r.get(col)
                if isinstance(v, str) and v or (not isinstance(v, str) and v is not None and not pd.isna(v)):
                    print(f"    {col:12}: {v}")
    print(f"\nSaved {len(df)} stocks to {out}  ({(datetime.now() - started).seconds}s)")


if __name__ == "__main__":
    main()
