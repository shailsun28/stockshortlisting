"""Moneycontrol research for the latest hourly shortlist (written by hrly_fno_nonfno_shortlist.py).

For every shortlisted stock it collects from Moneycontrol (endpoints listed in Moneycontrol_Api.md):
  Forecast     analyst target price high / mean / low and upside vs LTP, analyst rating and count
  MC Insights  stock score (0-100) and its classification (financial strength, growth, valuation)
  Essentials   MC Essentials checklist pass %
  SWOT         number of strengths / weaknesses / opportunities / threats with the visible items
  Vitals       Altman Z, DuPont (ROE), Graham number, Ohlson O and the other stock-vital scores
  Scanners     fundamental and technical scanners the stock appears in today
  Broker       latest broker research calls (broker, date, BUY/SELL, target)
  Ratios       EPS, margins, ROE, ROCE, debt/equity, current ratio, P/E, P/B, EV/EBITDA (last 2 years)
  Cash flow    operating / investing / financing / net cash flow (last 3 years)
  Shareholding promoter, FII, DII, public holding trend over 5 quarters and promoter pledge

Moneycontrol uses its own stock id; the NSE symbol is mapped once through its search and cached in
~/shortlist/mc_scid_map.json. It only reads the shortlist CSVs and writes nothing else.
Pro-only parts of Moneycontrol (the locked SWOT/essentials details, locked scanners) are not shown.

Usage:
  python3 mc_shortlist_check.py                       # latest shortlisted_fno / shortlisted_allmarket_nonfno CSVs
  python3 mc_shortlist_check.py --top 5               # only the top 5 rows of each shortlist
  python3 mc_shortlist_check.py --symbols TCS,SBIN    # given NSE symbols instead of the shortlist
  python3 mc_shortlist_check.py --csv mc.csv          # also save a one-row-per-stock summary
"""
import argparse
import html
import json
import os
import re
import time

import pandas as pd
import requests

from shortlist_events_check import SHORTLIST_DIR, latest_shortlists

WWW = "https://www.moneycontrol.com/"
API = "https://api.moneycontrol.com/mcapi/"
PRICE = "https://priceapi.moneycontrol.com/pricefeed/nse/equitycash/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "application/json, text/html, */*",
    "Referer": WWW,
    "auth-token": "-1",               # what the page sends for a visitor who is not logged in
}
MAP_FILE = os.path.join(os.path.expanduser("~"), "shortlist", "mc_scid_map.json")
RATIO_ROWS = {   # row label in Moneycontrol's ratio tables -> short name
    "Basic EPS (Rs.)": "EPS", "Operating Margin (%)": "OPM%", "Net Profit Margin (%)": "NPM%",
    "Return on Networth / Equity (%)": "ROE%", "ROCE (%)": "ROCE%", "Debt to Equity (x)": "D/E",
    "Current Ratio (X)": "CurrRatio", "P/E (x)": "PE", "P/B (x)": "PB", "EV/EBITDA (x)": "EV/EBITDA",
}
CASH_ROWS = {"Operating Activities": "Operating", "Investing Activities": "Investing",
             "Financing Activities": "Financing", "Net Cash Flow": "Net"}


# ---------------------------------------------------------------- helpers
def get(s, url, params=None, as_json=True, tries=3):
    for i in range(tries):
        try:
            r = s.get(url, params=params, timeout=25)
            if r.status_code == 200:
                return r.json() if as_json else r.text
            if r.status_code in (204, 404, 422):
                return None
        except (requests.RequestException, ValueError):
            pass
        time.sleep(1 + i)
    return None


def data_of(j):
    return (j or {}).get("data") or {} if isinstance(j, dict) else {}


def plain(h):
    h = re.sub(r"(?s)<style.*?</style>|<script.*?</script>", " ", h or "")
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def num(x):
    try:
        return float(str(x).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- NSE symbol -> Moneycontrol id
def resolve(s, symbol, cache):
    if symbol in cache:
        return cache[symbol]
    rows = get(s, WWW + "mccode/common/autosuggestion_solr.php",
               {"classic": "true", "query": symbol, "type": "1", "format": "json"}) or []
    for r in rows if isinstance(rows, list) else []:
        # pdt_dis_nm looks like "Patanjali Foods&nbsp;<span>INE619A01035, PATANJALI, 500368</span>"
        ids = [x.strip() for x in plain(r.get("pdt_dis_nm", "")).split(",")]
        if len(ids) >= 2 and symbol.upper() in [x.upper() for x in ids[1:2]] or \
                any(x.upper() == symbol.upper() for x in ids if " " not in x):
            isin = next((x.split()[-1] for x in ids if re.fullmatch(r".*INE\w{9}", x)), "")
            cache[symbol] = {"sc_id": r.get("sc_id"), "url": r.get("link_src"), "name": r.get("name"),
                             "isin": isin}
            return cache[symbol]
    return None


# ---------------------------------------------------------------- sections
def forecast(s, sc):
    out = {}
    pf = data_of(get(s, API + "v1/stock/estimates/price-forecast", {"scId": sc, "ex": "N", "deviceType": "W"}))
    for k in ("high", "mean", "low"):
        out[f"tgt_{k}"] = num(pf.get(k))
    ar = data_of(get(s, API + "v1/stock/estimates/analyst-rating", {"deviceType": "W", "scId": sc, "ex": "N"}))
    out["rating"] = ar.get("finalRating") or ""
    out["analysts"] = ar.get("analystCount") or ""
    out["rating_split"] = ", ".join(f"{r.get('name')} {r.get('value')}%" for r in ar.get("ratings") or [])   # % of analysts
    q = data_of(get(s, PRICE + sc))
    out["ltp"] = num(q.get("pricecurrent"))
    if out["ltp"] and out.get("tgt_mean"):
        out["upside%"] = round((out["tgt_mean"] / out["ltp"] - 1) * 100, 1)
    return out


def insights(s, sc):
    d = data_of(get(s, API + "extdata/v2/mc-insights", {"scId": sc, "type": "c", "deviceType": "W", "appVersion": "185"}))
    c = d.get("classification") or {}
    return {"mc_score": c.get("stockScore"), "mc_insight": c.get("longDesc") or c.get("name") or ""}


def essentials(s, sc):
    h = get(s, WWW + "mc/widget/mcessentials", {"classic": "true", "sc_did": sc, "sc_id": sc, "device_type": "W"},
            as_json=False)
    m = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(Pass|Fail)", plain(h), re.I)
    return {"essentials": f"{m.group(1)}% {m.group(2).title()}" if m else ""}


def swot(s, sc):
    parts, items = [], []
    for t, label in (("S", "S"), ("W", "W"), ("O", "O"), ("T", "T")):
        d = data_of(get(s, API + "swot/v2/details", {"deviceType": "W", "scId": sc, "type": t}))
        m = re.search(r"\((\d+)\)", d.get("count") or "")
        parts.append(f"{label}{m.group(1) if m else '?'}")
        items += [f"{label}: {x.strip()}" for x in d.get("info") or []]
    return {"swot": " ".join(parts), "swot_items": " | ".join(items)}


def vitals(s, sc, url):
    slug = "/".join(url.rstrip("/").split("/")[-2:]) if url else ""
    h = get(s, WWW + "mc/widget/stockvitals", {"classic": "true", "sc_did": sc, "sc_id": sc, "slug": slug},
            as_json=False) or ""
    found = []
    for li in re.findall(r"(?s)<li[^>]*>(.*?)</li>", h):
        bits = [plain(b) for b in re.split(r"<[^>]+>", li)]
        bits = [b for b in bits if b]
        if len(bits) >= 2 and re.search(r"score|number|ratio|z\b", bits[0], re.I):
            found.append(f"{bits[0]} {bits[1]}" + (f" ({bits[2]})" if len(bits) > 2 else ""))
    return {"vitals": " | ".join(found)}


def scanners(s, sc, isin):
    h = get(s, WWW + "mc/widget/stockscans", {"classic": "true", "sc_did": sc, "sc_id": sc, "isin_id": isin},
            as_json=False) or ""
    out = {}
    for key, tab in (("fund_scans", "fundamental_scanner_model_tab"), ("tech_scans", "technical_scanner_model_tab")):
        i = h.find(f'id="{tab}"')
        if i < 0:   # fall back to the on-page tab
            i = h.find(f'id="{tab.replace("_model", "")}"')
        j = min([x for x in (h.find('id="fundamental_scanner', i + 10), h.find('id="technical_scanner', i + 10)) if x > 0]
                or [len(h)])
        block = h[i:j] if i >= 0 else ""
        names = []
        for b in block.split('class="show common_cls add')[1:]:
            m = re.search(r'class="blkTxtOne">([^<]+)</a>', b)
            if m:
                names.append(html.unescape(m.group(1).strip()) + (" (Pro)" if b.startswith(" pro_super_button") else ""))
        out[key] = "; ".join(dict.fromkeys(names))
    return out


def broker(s, sc, n):
    d = data_of(get(s, API + "v1/stock/broker-research", {"scId": sc, "page": 1}))
    rows = (d.get("broker_research_data") or [])[:n]
    return {"broker": " | ".join(f"{r.get('recommend_date')} {r.get('organization')}: {r.get('recommend_flag')} "
                                 f"tgt {r.get('target')} (at {r.get('recommended_price')})" for r in rows)}


def fin_tables(s, sc, ref):
    for kind in ("C", "S"):   # consolidated first, standalone if the company has none
        h = get(s, WWW + "mc/widget/mcfinancials/getFinancialData",
                {"classic": "true", "device_type": "W", "referenceId": ref, "requestType": kind, "scId": sc,
                 "frequency": "12"}, as_json=False)
        tabs = parse_tables(h)
        if tabs:
            return kind, tabs
    return "", []


def parse_tables(h):
    """HTML tables -> DataFrames (first row = header). Plain regex so no lxml/bs4 is needed."""
    tabs = []
    for t in re.findall(r"(?is)<table.*?</table>", h or ""):
        rows = [[plain(c) for c in re.findall(r"(?is)<t[hd][^>]*>(.*?)</t[hd]>", tr)]
                for tr in re.findall(r"(?is)<tr.*?</tr>", t)]
        rows = [r for r in rows if r]
        if len(rows) > 1:
            width = len(rows[0])
            body = [r[:width] + [""] * (width - len(r)) for r in rows[1:]]
            tabs.append(pd.DataFrame(body, columns=rows[0]))
    return tabs


def ratios_cash(s, sc):
    out = {}
    kind, tabs = fin_tables(s, sc, "ratios")
    years = []
    for t in tabs:
        years = [c for c in t.columns[1:] if re.match(r"[A-Z][a-z]{2} \d{4}", str(c))][:2]
        for _, r in t.iterrows():
            name = RATIO_ROWS.get(str(r.iloc[0]).strip())
            if name and years:
                out[name] = " / ".join(str(r[y]) for y in years)
    out["ratio_years"] = (" / ".join(years) + (" consolidated" if kind == "C" else " standalone")) if years else ""
    kind, tabs = fin_tables(s, sc, "cash-flow")
    if tabs:
        t = tabs[0]
        years = [c for c in t.columns[1:] if re.match(r"[A-Z][a-z]{2} \d{4}", str(c))][:3]
        for _, r in t.iterrows():
            name = CASH_ROWS.get(str(r.iloc[0]).strip())
            if name:
                out[f"CF_{name}"] = " / ".join(str(r[y]) for y in years)
        out["cf_years"] = " / ".join(years) + " (Rs cr)"
    return out


def shareholding(s, url):
    h = get(s, url, as_json=False) if url else None
    m = re.search(r"var trend_jsn = '(\{.*?\})';", h or "")
    if not m:
        return {}
    trend = json.loads(m.group(1))
    out, parts = {}, []
    for holder in ("Promoter", "FII", "DII", "Public"):
        q = trend.get(holder) or {}
        if not q:
            continue
        qtrs = list(q)                    # oldest -> latest
        vals = [q[x].get("Holding") for x in qtrs]
        latest, prev, first = vals[-1], vals[-2] if len(vals) > 1 else None, vals[0]
        out[f"{holder}%"] = latest
        out[f"{holder}_qoq"] = round(latest - prev, 2) if prev is not None else None   # change vs last quarter
        chg = lambda a: f"{latest - a:+.2f}" if a is not None else "n/a"
        parts.append(f"{holder} {latest}% (qoq {chg(prev)}, {len(vals) - 1}q {chg(first)})")
        if holder == "Promoter":
            out["pledge%"] = q[qtrs[-1]].get("Pledge")
        out["sh_qtr"] = qtrs[-1]
    out["shareholding"] = "; ".join(parts)
    return out


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=SHORTLIST_DIR, help="folder with the shortlisted_*.csv files")
    ap.add_argument("--top", type=int, default=0, help="only the top N stocks of each shortlist (0 = all)")
    ap.add_argument("--symbols", help="comma-separated NSE symbols to check instead of the shortlist")
    ap.add_argument("--brokers", type=int, default=3, help="number of latest broker calls to show (default 3)")
    ap.add_argument("--csv", help="also save the result to this CSV file")
    a = ap.parse_args()

    if a.symbols:
        shortlist = pd.DataFrame({"List": "given", "Stock": [x.strip().upper() for x in a.symbols.split(",") if x.strip()],
                                  "dly_RTO": None, "prchg%": None})
    else:
        shortlist = latest_shortlists(a.dir, a.top)
    if shortlist.empty:
        return

    s = requests.Session()
    s.headers.update(HEADERS)
    cache = {}
    if os.path.exists(MAP_FILE):
        with open(MAP_FILE) as f:
            cache = json.load(f)

    rows = []
    for _, r in shortlist.iterrows():
        sym = r["Stock"]
        mc = resolve(s, sym, cache)
        row = {"List": r["List"], "Stock": sym}
        if not mc:
            row["note"] = "not found on Moneycontrol"
            rows.append(row)
            continue
        sc = mc["sc_id"]
        row.update({"mc_id": sc, "name": mc.get("name")})
        for part in (lambda: forecast(s, sc), lambda: insights(s, sc), lambda: essentials(s, sc), lambda: swot(s, sc),
                     lambda: vitals(s, sc, mc.get("url")), lambda: scanners(s, sc, mc.get("isin", "")),
                     lambda: broker(s, sc, a.brokers), lambda: ratios_cash(s, sc), lambda: shareholding(s, mc.get("url"))):
            try:
                row.update(part())
            except Exception as e:          # one broken section should not stop the others
                row.setdefault("note", "")
                row["note"] += f" {type(e).__name__}: {e}"
            time.sleep(0.15)
        rows.append(row)

    os.makedirs(os.path.dirname(MAP_FILE), exist_ok=True)
    with open(MAP_FILE, "w") as f:
        json.dump(cache, f, indent=1)

    for row in rows:
        print(f"\n[{row['List']}] {row['Stock']}  {row.get('name', '')}  (Moneycontrol id {row.get('mc_id', '-')})")
        if row.get("note"):
            print(f"    note        : {row['note'].strip()}")
        if "mc_id" not in row:
            continue
        up = f"  upside {row['upside%']:+.1f}%" if row.get("upside%") is not None else ""
        if row.get("tgt_mean"):
            print(f"    Forecast    : LTP {row.get('ltp')}  target mean {row['tgt_mean']:g} "
                  f"(low {row.get('tgt_low'):g}, high {row.get('tgt_high'):g}){up}")
        if row.get("rating"):
            print(f"    Analysts    : {row['rating']} ({row.get('analysts')} analysts; {row.get('rating_split')})")
        if row.get("mc_score") is not None:
            print(f"    MC Insights : score {row['mc_score']}/100 - {row.get('mc_insight')}")
        for label, key in (("Essentials", "essentials"), ("SWOT", "swot"), ("  items", "swot_items"),
                           ("Vitals", "vitals"), ("Fund. scans", "fund_scans"), ("Tech. scans", "tech_scans"),
                           ("Broker", "broker")):
            if row.get(key):
                print(f"    {label:12}: {row[key]}")
        if row.get("ratio_years"):
            print(f"    Ratios      : ({row['ratio_years']})")
            print("                  " + "  ".join(f"{v} {row[v]}" for v in RATIO_ROWS.values() if row.get(v)))
        if row.get("cf_years"):
            print(f"    Cash flow   : ({row['cf_years']})  " +
                  "  ".join(f"{k} {row['CF_' + k]}" for k in CASH_ROWS.values() if row.get("CF_" + k)))
        if row.get("shareholding"):
            pledge = f"; promoter pledge {row['pledge%']}%" if row.get("pledge%") else ""
            print(f"    Shareholding: {row.get('sh_qtr')}: {row['shareholding']}{pledge}")
    if a.csv:
        pd.DataFrame(rows).to_csv(a.csv, index=False)
        print(f"\nSaved {a.csv}")


if __name__ == "__main__":
    main()
