"""
Daily shortlist + live earnings date.

Step 1: Shortlist stocks (same rule as daily_shortlist.py: DlyRto_10 > comparevalue).
Step 2: For the shortlisted stocks ONLY, fetch the earnings date from NSE
        using fetch_stock_data() from get_earning_date.py.
Step 3: Add RsDt / RsDays to the shortlist and save it.
"""
import os
import sys
import pgstore  # PostgreSQL 'marketdata' tables
from sqlalchemy import text
from db_reader import ENGINE
import warnings
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta, datetime
import pandas as pd
from tqdm import tqdm

warnings.filterwarnings("ignore")

from config import BASE_DIR, BASE_DIR_db  # machine-specific paths, see config.py
sys.path.insert(0, BASE_DIR)
from get_earning_date import fetch_stock_data  # noqa: E402

starttime = datetime.now()
print("Please wait script started at ", starttime)
today = date.today()
#today = date.today() - timedelta(1)   # previous day, same as daily_shortlist.py
getdate = today.strftime("%Y-%b-%d")

indiceslist = ['fno', 'allmarket_nonfno']
comparevalue = 2


def shortlist_stocks(stocks, tadf):
    """Return a DataFrame of stocks whose DlyRto_10 > comparevalue."""
    shortlist = []
    for line in stocks:
        hl_df = tadf[tadf['Stock'] == line].reset_index(drop=True)
        if hl_df.empty:
            print(f"No data for Stock {line}")
            continue
        if hl_df.loc[0, 'DlyRto_10'] > comparevalue:
            row = hl_df.iloc[:1, :].copy()
            row['LTP'] = row['LTP'].astype(float)
            shortlist.append(row)
    if not shortlist:
        return pd.DataFrame()
    return pd.concat(shortlist, ignore_index=True)

SMA_PERIODS = [5, 10, 15, 20, 30, 50, 100, 200]
AVG_DAYS = [1, 5, 10, 21]
TOP_N = 10  # Near* columns are filled for the top shortlisted stocks only


def price_history(symbols, asof):
    """Per symbol: last 200 trading days up to and including asof (newest first)
    with close price, traded value (crore) and traded quantity."""
    query = text("""
        SELECT symbol, date, close_price, turnover_lacs, ttl_trd_qnty FROM (
            SELECT *, row_number() OVER (PARTITION BY symbol ORDER BY date DESC) AS rn
            FROM nsestock_t WHERE symbol = ANY(:symbols) AND date <= :asof
        ) t WHERE rn <= :n ORDER BY symbol, date DESC
    """)
    with ENGINE.connect() as conn:
        df = pd.read_sql_query(query, conn, params={"symbols": list(symbols), "asof": asof,
                                                    "n": max(SMA_PERIODS)})
    for col in ["close_price", "turnover_lacs", "ttl_trd_qnty"]:
        df[col] = pd.to_numeric(df[col].astype(str).str.replace(",", "").str.strip(), errors="coerce")
    df["val_cr"] = df["turnover_lacs"] / 100
    return {sym: g.reset_index(drop=True) for sym, g in df.groupby("symbol")}


def nearest(gaps):
    """(period, pct) of the entry whose % gap is closest to 0, or (None, None)."""
    if not gaps:
        return None, None
    period = min(gaps, key=lambda n: abs(gaps[n]))
    return period, round(gaps[period], 2)


def add_near_columns(shortlist: pd.DataFrame, asof: str) -> pd.DataFrame:
    """For the top TOP_N rows (sorted by dly_RTO) add:
    NrSMA / NrSMA_pct  - the SMA (5..200 days) nearest to LTP and LTP's distance from it in %
    NrVal / NrVal_pct  - the 1/5/10/21-day average traded value that Tval is nearest to, and Tval's % vs it
    NrVol / NrVol_pct  - the same for traded quantity (negative % = nearing the average, positive = exceeding)
    Other rows keep empty values."""
    new_cols = ["NrSMA", "NrSMA_pct", "NrVal", "NrVal_pct", "NrVol", "NrVol_pct"]
    top = shortlist.head(TOP_N).reset_index(drop=True)
    if top.empty:
        return shortlist.assign(**{c: None for c in new_cols})
    history = price_history(top["Stock"], asof)
    rows = []
    for stock, ltp in zip(top["Stock"], top["LTP"]):
        h = history.get(stock)
        row = dict.fromkeys(new_cols)
        if h is not None and len(h):
            closes = h["close_price"]
            sma_gaps = {n: (ltp - closes.head(n).mean()) * 100 / closes.head(n).mean()
                        for n in SMA_PERIODS if len(closes) >= n}
            row["NrSMA"], row["NrSMA_pct"] = nearest(sma_gaps)
            # today's (asof) value against the average of the n days before it
            for col, label in (("val_cr", "NrVal"), ("ttl_trd_qnty", "NrVol")):
                latest, before = h[col].iloc[0], h[col].iloc[1:]
                gaps = {n: (latest - before.head(n).mean()) * 100 / before.head(n).mean()
                        for n in AVG_DAYS if len(before) >= n and before.head(n).mean()}
                row[label], row[f"{label}_pct"] = nearest(gaps)
        rows.append(row)
    top = pd.concat([top, pd.DataFrame(rows)], axis=1)
    return pd.concat([top, shortlist.iloc[TOP_N:]], ignore_index=True)


## Getting earning dates.
earn_path = os.path.join(BASE_DIR, "resultdate", "niftyallmarket_earnDate.csv")

earndf = pd.read_csv(earn_path) #/Users/shail/Documents/Trading/resultdate/niftyallmarket_earnDate.csv
earndf.loc[:, 'Date'] = pd.to_datetime(earndf['Date']).dt.date
earndf.loc[earndf['Date'].isna(), 'Date'] = today
def get_earning_dates(symbols):
    """Fetch earnings dates from NSE for the given symbols only."""
    encoded = [s.replace("&", "%26") for s in symbols]
    with ThreadPoolExecutor() as executor:
        results = list(tqdm(executor.map(fetch_stock_data, encoded), total=len(encoded)))
    earndf = pd.DataFrame(results, columns=["Stock", "Date", "Time", "Purpose", "AnnounceDate"])
    earndf['Stock'] = earndf['Stock'].str.replace('%26', '&', regex=False)
    earndf['RsDt'] = pd.to_datetime(earndf['Date'], format="%d-%b-%Y", errors='coerce').dt.date
    return earndf[['Stock', 'RsDt']]


query = "SELECT * FROM sma_vol WHERE date = :today"
print(query)
tadf = pgstore.read("sma_vol", query, today=str(today))

for indices in indiceslist:
    print(f"fetching data for index {indices}  ......")
    inputfile = os.path.join(BASE_DIR, "NiftyStocks", indices)
    #shortlisted = os.path.join(BASE_DIR, "shortlist", "daily", f"{indices}_daily_short_{getdate}.csv")
    shortlisted = os.path.join(os.path.expanduser("~"), "shortlist", "daily", f"{indices}_daily_short_{getdate}.csv")

    with open(inputfile, "r") as f:
        stocks = [line.strip() for line in f if line.strip()]

    # Step 1: shortlist
    short_df = shortlist_stocks(stocks, tadf)
    if short_df.empty:
        print(f"No stocks shortlisted for {indices}")
        continue
    print(f"{len(short_df)} stocks shortlisted for {indices}, fetching earnings dates ...")

    # Step 2: earnings date for shortlisted stocks only
    earndf = get_earning_dates(short_df['Stock'].tolist())

    # Step 3: add RsDt / RsDays
    short_df = short_df.merge(earndf, on='Stock', how='left')
    short_df['RsDays'] = short_df['RsDt'].apply(
        lambda d: (d - today).days if pd.notna(d) else None
    )

    rename_columns = {'HiPr': 'HIGH', 'AvgPr': 'VWAP', 'Val_CR': 'Tval', 'LoPr': 'Low',
                      'DlyRto_10': 'dly_RTO', 'Pr_chg_%': 'prchg%'}
    short_df = short_df.rename(columns=rename_columns)
    short_df = short_df.sort_values('dly_RTO', ascending=False).reset_index(drop=True)
    short_df = add_near_columns(short_df, str(today))

    # Gap of LTP from the day's low / high, in % of LTP
    short_df['DayLoNrP'] = ((short_df['LTP'] - short_df['Low']) * 100 / short_df['LTP']).round(2)
    short_df['DayHiNrP'] = ((short_df['HIGH'] - short_df['LTP']) * 100 / short_df['LTP']).round(2)
    # LTP above (+) or below (-) VWAP, in % of VWAP
    vwap = pd.to_numeric(short_df['VWAP'], errors='coerce')
    short_df['VwapDiffP'] = ((short_df['LTP'] - vwap) * 100 / vwap).round(2)
    short_df = short_df.drop(columns=['PvPr', 'OPEN_PRICE', 'VolAvg_10', 'DELIV_PER', 'NO_OF_TRADES'], errors='ignore')

    os.makedirs(os.path.dirname(shortlisted), exist_ok=True)
    #out_dir = os.path.join(os.path.expanduser("~"), "shortlist", "daily")
    #short_df.to_csv(out_dir, index=False)
    reordercol = ['Stock', 'Date', 'dly_RTO', 'prchg%', 'HIGH', 'LTP', 'VWAP', 'VwapDiffP','RsDt', 'RsDays',
       'NrSMA', 'NrSMA_pct', 'NrVal', 'NrVal_pct', 'NrVol', 'NrVol_pct','DayLoNrP', 'DayHiNrP', 'Vol','Tval']      
    short_df = short_df[reordercol]
    short_df.to_csv(shortlisted, index=False)
    print(short_df.head(10))
    print(f"Shortlist saved to {shortlisted}")

endtime = datetime.now()
print(" ******************  Task Completed! ********************* ")
print(f"Task completed at {endtime}, total time {endtime - starttime}")
