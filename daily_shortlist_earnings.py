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

    os.makedirs(os.path.dirname(shortlisted), exist_ok=True)
    #out_dir = os.path.join(os.path.expanduser("~"), "shortlist", "daily")
    #short_df.to_csv(out_dir, index=False)
    short_df.to_csv(shortlisted, index=False)
    print(short_df.head(10))
    print(f"Shortlist saved to {shortlisted}")

endtime = datetime.now()
print(" ******************  Task Completed! ********************* ")
print(f"Task completed at {endtime}, total time {endtime - starttime}")
