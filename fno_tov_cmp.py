"""F&O turnover: compare each of today's snapshots with the previous trading day's full-day total.

Reads  : mintov_eq_drv  (minute snapshots; value in rupees, volume in raw units)
         tov_eq_drv     (end-of-day totals; value and volume in lakh)
Writes : fno_tov_cmp    (PostgreSQL 'marketdata'), one row per instrument per snapshot.
         Key = (instrument, date, time), so re-running replaces rows instead of duplicating them.

Instruments: 'Index Futures' and 'Index Options' (edit INSTRUMENTS to add more).
Measures   : premiumturnover, oivalue, averagetrade, value (lakh), volume (lakh).
Each snapshot is stored with the previous trading day's end-of-day figures and as a percentage of
them (*_pct_eod), e.g. value_pct_eod = 80 means today's value so far is 80% of yesterday's full day.
premiumturnover and oivalue use the same units in both source tables, so no conversion is needed.
An index-futures premiumturnover is 0 in the source, so its percentage is empty.

Usage:  python3 fno_tov_cmp.py              latest date in mintov_eq_drv
        python3 fno_tov_cmp.py --date 2026-12-17
        python3 fno_tov_cmp.py --all        every date in mintov_eq_drv (backfill)
"""
import argparse
from datetime import datetime

import numpy as np
import pandas as pd
from sqlalchemy import text

import pgstore  # PostgreSQL 'marketdata' tables
from db_reader import ENGINE

TABLE = "fno_tov_cmp"
pgstore.KEYS[TABLE] = ["instrument", "date", "time"]   # so a re-run replaces instead of duplicating
INSTRUMENTS = ["Index Futures", "Index Options"]

# measure name -> column in the snapshot frame
MEASURES = {"premium": "premiumturnover", "oivalue": "oivalue", "avgtrade": "avgtrade",
            "value": "value_lac", "volume": "volume_lac"}


def pct(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a * 100 / b.replace(0, np.nan)).round(2)


def snapshots(conn, day: str) -> pd.DataFrame:
    """Minute snapshots for one day, value / volume converted to lakh like tov_eq_drv."""
    df = pd.read_sql_query(text(
        "SELECT instrument, date, time, mkttimestamp, premiumturnover, oivalue, averagetrade, value, volume "
        "FROM mintov_eq_drv WHERE date = :d AND instrument = ANY(:ins) ORDER BY time"),
        conn, params={"d": day, "ins": INSTRUMENTS})
    # two runs can land in the same minute: keep the later one so (instrument, time) is unique
    df = df.drop_duplicates(["instrument", "time"], keep="last").reset_index(drop=True)
    df["value_lac"] = df["value"] / 1e5
    df["volume_lac"] = df["volume"] / 1e5
    df["avgtrade"] = df["averagetrade"]
    return df.drop(columns=["value", "volume", "averagetrade"])


def build(day: str) -> pd.DataFrame:
    with ENGINE.connect() as conn:
        today = snapshots(conn, day)
        if today.empty:
            return today
        prev_date = conn.execute(text("SELECT max(date) FROM tov_eq_drv WHERE date < :d"), {"d": day}).scalar()
        if prev_date is None:
            print(f"{day}: no earlier day in tov_eq_drv, nothing to compare with")
            return pd.DataFrame()
        eod = pd.read_sql_query(text(
            "SELECT instrument, premiumturnover, oivalue, averagetrade, value_lac, volume_lac "
            "FROM tov_eq_drv WHERE date = :d AND instrument = ANY(:ins)"),
            conn, params={"d": prev_date, "ins": INSTRUMENTS}).rename(columns={"averagetrade": "avgtrade"})

    out = today.copy()
    out["prev_date"] = prev_date
    out = out.merge(eod.rename(columns={c: f"prev_{c}_eod" for c in MEASURES.values()}),
                    on="instrument", how="left")
    for name, col in MEASURES.items():
        out[f"{name}_pct_eod"] = pct(out[col], out[f"prev_{col}_eod"])
    out = out.rename(columns={f"prev_{c}_eod": f"prev_{n}_eod" for n, c in MEASURES.items()})
    return out.round(2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", help="trading date YYYY-MM-DD (default: latest in mintov_eq_drv)")
    ap.add_argument("--all", action="store_true", help="process every date found in mintov_eq_drv")
    args = ap.parse_args()
    started = datetime.now()
    print("\n****************** Script run started at ...", started)

    with ENGINE.connect() as conn:
        dates = [r[0] for r in conn.execute(text("SELECT DISTINCT date FROM mintov_eq_drv ORDER BY date")).fetchall()]
    if not dates:
        print("mintov_eq_drv is empty, nothing to do.")
        return
    targets = dates if args.all else [args.date or dates[-1]]

    for day in targets:
        df = build(day)
        if df.empty:
            print(f"{day}: no rows to save")
            continue
        saved = pgstore.save(df, TABLE)
        parts = []
        for ins in INSTRUMENTS:
            r = df[df["instrument"] == ins].tail(1)
            if not r.empty:
                r = r.iloc[0]
                parts.append(f"{ins} {r['time']}: value {r['value_pct_eod']}% / volume {r['volume_pct_eod']}% / "
                             f"OI {r['oivalue_pct_eod']}%")
        print(f"{day}: saved {saved} rows to {TABLE}" + (" | " + " | ".join(parts) if parts else ""))
    print(f"The time taken to complete the task is {datetime.now() - started}")


if __name__ == "__main__":
    main()
