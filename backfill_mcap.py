"""Fill missing trading days in the PostgreSQL 'mcap' table from NSE's daily files.

    python3 backfill_mcap.py                          # preview, nothing is saved
    python3 backfill_mcap.py --apply                  # save the missing days
    python3 backfill_mcap.py --usdinr RBI.xls --apply # also fill USD/INR and dollar market cap

Market cap: the 'Total' row of mcap<ddmmyyyy>.csv inside NSE's PR<ddmmyy>.zip.
Nifty 50:   the 'idxsnapshot' table, else NSE's ind_close_all file.
USD/INR:    an export from https://rbi.org.in/scripts/ReferenceRateArchive.aspx
            (a reference rate, so it differs slightly from the futures price dailymcap.py saves).

Only dates not already in 'mcap' are added. With --usdinr, rows whose USD/INR is
still empty are filled as well. The futures expiry date is left empty.
"""
import argparse
import csv
import io
import time
import zipfile
from datetime import date, datetime, timedelta

import pandas as pd
import requests
from sqlalchemy import text

import pgstore
from db_reader import ENGINE

ARCHIVE = "https://nsearchives.nseindia.com"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0 Safari/537.36",
    "Referer": "https://www.nseindia.com/all-reports",
}


def download(session: requests.Session, url: str) -> "bytes | None":
    """File contents, or None if NSE has no file for that day (holiday)."""
    response = session.get(url, headers=HEADERS, timeout=30)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.content


def market_cap(session: requests.Session, day: date) -> "float | None":
    """Total NSE market cap in lakh crore rupees."""
    content = download(session, f"{ARCHIVE}/archives/equities/bhavcopy/pr/PR{day:%d%m%y}.zip")
    if content is None:
        return None
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        name = next(n for n in z.namelist() if n.lower().startswith("mcap"))
        for row in csv.reader(io.StringIO(z.read(name).decode("utf-8", "replace"))):
            cells = [c.strip() for c in row]
            # Use only the summary row; summing every line counts securities several times.
            # It has 'Total' as the symbol and no series (a listed company also uses TOTAL).
            if len(cells) > 3 and cells[1].lower() == "total" and not cells[2]:
                return float(cells[-1]) / 1e12
    raise ValueError(f"no 'Total' row in {name}")


def stored_nifty() -> dict:
    query = text("SELECT date, close, \"chg%\" AS pchg FROM idxsnapshot WHERE upper(sector) = 'NIFTY 50'")
    with ENGINE.connect() as conn:
        df = pd.read_sql_query(query, conn)
    df["pchg"] = pd.to_numeric(df["pchg"], errors="coerce")
    return {r.date[:10]: (r.close, r.pchg) for r in df.itertuples()}


def downloaded_nifty(session: requests.Session, day: date) -> tuple:
    content = download(session, f"{ARCHIVE}/content/indices/ind_close_all_{day:%d%m%Y}.csv")
    if content is None:
        return None, None
    df = pd.read_csv(io.BytesIO(content))
    row = df[df["Index Name"].str.strip().str.upper() == "NIFTY 50"].iloc[0]
    return float(row["Closing Index Value"]), float(row["Change(%)"])


def read_usdinr(path: str) -> dict:
    """{'YYYY-MM-DD': rate} from an RBI export (Excel, HTML saved as .xls, or CSV)."""
    for reader in (lambda: [pd.read_excel(path, header=None)],
                   lambda: pd.read_html(path, header=None),
                   lambda: [pd.read_csv(path, header=None, names=range(8))]):
        try:
            tables = reader()
        except Exception:
            continue
        rates = {}
        for table in tables:
            for row in table.itertuples(index=False):
                day = rate = None
                for cell in row:
                    value = str(cell).strip()
                    if day is None:
                        for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d %b %Y", "%d-%b-%Y", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
                            try:
                                day = datetime.strptime(value, fmt).date().isoformat()
                                break
                            except ValueError:
                                pass
                        continue
                    number = pd.to_numeric(value, errors="coerce")
                    if 50 <= number <= 200:  # plausible USD/INR; skips other columns
                        rate = float(number)
                        break
                if day and rate:
                    rates[day] = rate
        if rates:
            return rates
    raise SystemExit(f"Could not find dates and USD rates in {path}")


def fill_empty_usdinr(rates: dict, apply: bool) -> None:
    with ENGINE.connect() as conn:
        rows = conn.execute(text("SELECT date, laccrinr FROM mcap WHERE usdinr IS NULL")).fetchall()
    todo = [(d, rates[d], round(cap / rates[d], 2)) for d, cap in rows if d in rates and cap]
    print(f"Existing rows with empty USD/INR that can be filled: {len(todo)}")
    if apply and todo:
        with ENGINE.begin() as conn:
            conn.execute(text("UPDATE mcap SET usdinr = :rate, trdollar = :usd WHERE date = :day"),
                         [{"day": d, "rate": str(r), "usd": u} for d, r, u in todo])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", type=date.fromisoformat, help="default: first date already in mcap")
    parser.add_argument("--end", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    parser.add_argument("--usdinr", help="RBI reference rate export file")
    parser.add_argument("--apply", action="store_true", help="save to the database")
    args = parser.parse_args()

    rates = read_usdinr(args.usdinr) if args.usdinr else {}
    with ENGINE.connect() as conn:
        have = {str(r[0])[:10] for r in conn.execute(text("SELECT DISTINCT date FROM mcap"))}
    start = args.start or date.fromisoformat(min(have))
    days = [d for d in (start + timedelta(i) for i in range((args.end - start).days + 1))
            if d.weekday() < 5 and d.isoformat() not in have]
    print(f"{len(days)} weekdays from {start} to {args.end} are not in mcap")

    nifty = stored_nifty()
    rows, holidays, failed = [], 0, []
    session = requests.Session()
    for n, day in enumerate(days, 1):
        key = day.isoformat()
        try:
            cap = market_cap(session, day)
            if cap is None:
                holidays += 1
                continue
            close, pchg = nifty.get(key) or downloaded_nifty(session, day)
            rate = rates.get(key)
            rows.append({
                "Date": key, "nifty": close, "Pchg": pchg,
                "TrDollar": round(cap / rate, 2) if rate else None,
                "lacCRinr_adj": f"{cap:,.2f}", "lacCRinr": round(cap, 5),
                "USDINR": f"{rate:.4f}" if rate else None, "FuExDate": None,
            })
        except Exception as e:
            failed.append(f"{key}: {e}")
        if n % 25 == 0:
            print(f"  {n}/{len(days)} checked")
        time.sleep(0.5)  # be gentle with NSE

    print(f"{len(rows)} days found, {holidays} without a file (holidays), {len(failed)} failed")
    for line in failed[:10]:
        print("  ", line)
    if rows:
        df = pd.DataFrame(rows)
        print(df if len(df) <= 10 else pd.concat([df.head(5), df.tail(5)]))
        if args.apply:
            print(f"Saved {pgstore.save(df, 'mcap')} rows to mcap")
    if rates:
        fill_empty_usdinr(rates, args.apply)
    if not args.apply:
        print("Preview only. Add --apply to save.")


if __name__ == "__main__":
    main()
