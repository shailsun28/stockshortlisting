"""Fill trading days missing from the tables the evening jobs write.

    python3 backfill_daily.py           # preview: list what is missing
    python3 backfill_daily.py --apply   # download / calculate and save it

Only missing dates are saved. Download and parsing code is taken from the daily
scripts themselves, so this also shows whether that code still works.
The trading calendar is every date present in 'mcap' or 'nsestock_t'.
"""
import argparse
import ast
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from sqlalchemy import text

import pgstore
from db_reader import ENGINE

HERE = Path(__file__).resolve().parent
START = "2025-05-23"
FO_TABLES = ["participant_oi", "participant_vol", "fnototal", "fuidx", "fustk"]


def functions_from(script: str) -> dict:
    """Load a daily script's imports and functions without running the script itself."""
    tree = ast.parse((HERE / script).read_text())
    tree.body = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef))
                 or (isinstance(n, ast.Assign) and all(isinstance(t, ast.Name) and t.id.isupper() for t in n.targets))]
    namespace = {"__file__": str(HERE / script)}
    exec(compile(tree, script, "exec"), namespace)
    return namespace


def dates_in(table: str) -> set:
    with ENGINE.connect() as conn:
        rows = conn.execute(text(f'SELECT DISTINCT left(date::text, 10) FROM "{table}" WHERE date::text >= :s'),
                            {"s": START})
        return {r[0] for r in rows}


def missing(table: str, calendar: list) -> list:
    have = dates_in(table)
    return [d for d in calendar if d not in have]


def each_day(name: str, days: list, work) -> None:
    """Run work(day) for each date; one failure does not stop the rest."""
    saved, failed = 0, []
    for n, day in enumerate(days, 1):
        try:
            if work(day):
                saved += 1
            else:
                failed.append(f"{day}: no file")
        except Exception as e:
            failed.append(f"{day}: {type(e).__name__}: {str(e)[:80]}")
        if n % 20 == 0:
            print(f"  {name}: {n}/{len(days)}", flush=True)
        time.sleep(0.5)  # be gentle with NSE
    print(f"{name}: saved {saved} of {len(days)} days; {len(failed)} not saved", flush=True)
    for line in failed[:8]:
        print("    ", line)


def backfill_fo_reports(gaps: dict) -> None:
    fo = functions_from("fnodailydata.py")
    days = sorted(set().union(*gaps.values()))

    def work(day: str) -> bool:
        ddmmyyyy = datetime.fromisoformat(day).strftime("%d%m%Y")
        done = False
        for table, kind in (("participant_oi", "oi"), ("participant_vol", "vol")):
            if day in gaps[table]:
                df = fo["csv_from_url"](f"https://nsearchives.nseindia.com/content/nsccl/fao_participant_{kind}_{ddmmyyyy}.csv")
                if df is not None:
                    done |= pgstore.save(fo["clean_columns"](df, day), table) > 0
        if not any(day in gaps[t] for t in ("fnototal", "fuidx", "fustk")):
            return done
        files = fo["df_from_zip"](f"https://nsearchives.nseindia.com/archives/fo/mkt/fo{ddmmyyyy}.zip")
        if not files:
            return done
        files = {name.rsplit("/", 1)[-1]: df for name, df in files.items()}  # some zips use a folder
        if day in gaps["fnototal"]:
            total = fo["clean_columns"](files[f"fo_{ddmmyyyy}"], day)
            done |= pgstore.save(total[~total["product"].str.strip().str.lower().eq("vol futures")], "fnototal") > 0
        if day in gaps["fuidx"]:
            # Same TOTAL row and calculated columns as fnodailydata.py
            idx = fo["clean_columns"](files[f"futidx{ddmmyyyy}"], day)
            sums = idx.groupby("Date", as_index=False)[
                ["noofconsTrd", "TrdQty", "totTrdvalrsincrs", "OIqtyasatendoftradinghrs"]].sum()
            sums["symbol"] = "TOTAL"
            idx = pd.concat([idx, sums], ignore_index=True)
            idx["ValPerQty"] = round(idx["totTrdvalrsincrs"] * 1e7 / idx["TrdQty"], 3)
            idx["OI_eod_val_cr"] = round(idx["OIqtyasatendoftradinghrs"] * idx["ValPerQty"] / 1e7, 3)
            done |= pgstore.save(idx[["Date", "symbol", "ValPerQty", "noofconsTrd", "TrdQty",
                                      "OIqtyasatendoftradinghrs", "totTrdvalrsincrs", "OI_eod_val_cr"]], "fuidx") > 0
        if day in gaps["fustk"]:
            stk = fo["clean_columns"](files[f"futstk{ddmmyyyy}"], day)
            done |= pgstore.save(stk.drop(columns=["sno"]), "fustk") > 0
        return done

    each_day("F&O reports", days, work)


def backfill_fii(days: list) -> None:
    fii = functions_from("fiistatsdaily.py")

    def work(day: str) -> bool:
        url_date = datetime.fromisoformat(day).strftime("%d-%b-%Y")
        raw = fii["get_df_from_url"](f"https://nsearchives.nseindia.com/content/fo/fii_stats_{url_date}.xls")
        df = fii["clean_fii_data"](raw, day)
        if df is None or df.empty:
            return False
        df["NetAmt_cr"] = df["Buy_Amt_Cr"] - df["Sell_Amt_Cr"]
        df["Netcon"] = df["Buy_Contracts"] - df["Sell_Contracts"]
        return pgstore.save(df, "fii") > 0

    each_day("FII stats", days, work)


def backfill_index_snapshot(days: list) -> None:
    snap = functions_from("idx_daily_snap.py")

    def work(day: str) -> bool:
        df = snap["getIndexfile"](datetime.fromisoformat(day))
        if df is None:
            return False
        df["Date"] = pd.to_datetime(df["Date"], format="%d-%m-%Y").dt.strftime("%Y-%m-%d")
        return pgstore.save(df, "idxsnapshot") > 0

    each_day("index snapshot", days, work)


def backfill_growth(table: str, fetch_name: str, days: list) -> None:
    """NSE serves these a month at a time."""
    fetch = functions_from("cmfno_growth_mulmonths.py")[fetch_name]
    saved, failed = 0, []
    for month in sorted({d[:7] for d in days}):
        first = date.fromisoformat(month + "-01")
        try:
            df = fetch(str(first.year), first.strftime("%b"))
            df = df[df["Date"].isin(days)]
            saved += pgstore.save(df, table)
        except Exception as e:
            failed.append(f"{month}: {type(e).__name__}: {str(e)[:100]}")
        time.sleep(1)
    print(f"{table}: saved {saved} of {len(days)} days", flush=True)
    for line in failed[:8]:
        print("    ", line)


def backfill_sma_vol(days: list) -> None:
    """Calculated from nsestock_t with the same formulas as deliveryratio_cal.py."""
    since = (date.fromisoformat(days[0]) - timedelta(days=60)).isoformat()
    df = pgstore.read("nsestock_t", "SELECT * FROM nsestock_t WHERE date >= :since", since=since)
    df = df.rename(columns={"TURNOVER_LACS": "Val_CR", "TTL_TRD_QNTY": "Vol", "HIGH_PRICE": "HiPr",
                            "LAST_PRICE": "LTP", "AVG_PRICE": "AvgPr", "CLOSE_PRICE": "ClPr",
                            "PREV_CLOSE": "PvPr", "LOW_PRICE": "LoPr", "SYMBOL": "Stock", "DATE": "Date"})
    for col in ["DELIV_QTY", "DELIV_PER"]:
        df[col] = pd.to_numeric(df[col].astype(str).str.strip(), errors="coerce")
    df["Val_CR"] = round(df["Val_CR"] / 100, 3)
    df = df.sort_values(["Stock", "Date"])
    grouped = df.groupby("Stock", sort=False)
    for col, name in (("DELIV_QTY", "DlyAvg_10"), ("Vol", "VolAvg_10")):
        # average of the 10 trading days before each date
        df[name] = grouped[col].transform(lambda s: s.rolling(10).mean().shift(1)).round(1)
    df["DlyRto_10"] = round(df["DELIV_QTY"].div(df["DlyAvg_10"]), 1)
    df["Pr_chg_%"] = round((df["ClPr"] - df["PvPr"]) * 100 / df["PvPr"], 2)
    out = df[df["Date"].isin(days)][pgstore.COLUMNS["sma_vol"]]
    for day, rows in out.groupby("Date"):
        pgstore.save(rows, "sma_vol")
    print(f"sma_vol: saved {out['Date'].nunique()} of {len(days)} days ({len(out):,} rows)", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="download and save the missing days")
    args = parser.parse_args()

    today = date.today().isoformat()  # today's files appear in the evening; the cron jobs get them
    calendar = sorted(d for d in dates_in("mcap") | dates_in("nsestock_t") if d < today)
    fo_gaps = {t: set(missing(t, calendar)) for t in FO_TABLES}
    gaps = {t: missing(t, calendar) for t in ["fii", "idxsnapshot", "cm_growth", "fno_growth", "sma_vol"]}
    for table, days in {**{t: sorted(v) for t, v in fo_gaps.items()}, **gaps}.items():
        print(f"{table:16} missing {len(days):3} days" + (f" ({days[0]} .. {days[-1]})" if days else ""))
    if not args.apply:
        print("Preview only. Add --apply to save.")
        return

    if gaps["sma_vol"]:
        backfill_sma_vol(gaps["sma_vol"])
    if gaps["cm_growth"]:
        backfill_growth("cm_growth", "fetch_cm_data", gaps["cm_growth"])
    if gaps["fno_growth"]:
        backfill_growth("fno_growth", "fetch_fno_data", gaps["fno_growth"])
    if any(fo_gaps.values()):
        backfill_fo_reports(fo_gaps)
    if gaps["fii"]:
        backfill_fii(gaps["fii"])
    if gaps["idxsnapshot"]:
        backfill_index_snapshot(gaps["idxsnapshot"])
    # Percentage tables are rebuilt from the tables filled above
    for script in ("fno_pct_cal.py", "oi_vol_fno_pct_daily.py"):
        result = subprocess.run([sys.executable, str(HERE / script)], capture_output=True, text=True)
        print(f"{script}: {'ok' if result.returncode == 0 else 'FAILED ' + result.stderr.strip()[-300:]}")


if __name__ == "__main__":
    main()
