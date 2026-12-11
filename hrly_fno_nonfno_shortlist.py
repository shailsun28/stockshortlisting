# This script to compare current delivery value for hourly collected data from web and stored to db. The compare value is also called from with sma and vol change data.
from tqdm import tqdm
import numpy as np
from datetime import date, timedelta, datetime
import pandas as pd
from sqlalchemy import text
import os
starttime = datetime.now()
print (f"Script started at {starttime.strftime('%H:%M:%S')}")
#BASE_DIR = "/Users/shail/Documents/Trading"
#BASE_DIR_db = "/Users/shail/Documents/Trading/market-turnover/db"
from config import BASE_DIR  # machine-specific paths, see config.py
from db_reader import ENGINE  # PostgreSQL 'marketdata' connection

# PostgreSQL columns are lowercase; map them back to the names used below
HOURLY_COLS = {c.lower(): c for c in [
    "Stock", "Date", "Runtime", "Tvalue", "Tvol", "qtyDiff", "cur_trd_qty",
    "cur_dly", "LTP", "Open", "High", "Low", "VWAP", "PrChgP", "PrChg"]}

def load_history(symbols):
    """Latest 30 completed days per symbol in one query (the longest average needs 21)."""
    query = text("""
        SELECT * FROM (
            SELECT *, row_number() OVER (PARTITION BY symbol ORDER BY date DESC) AS rn
            FROM nsestock_t WHERE symbol = ANY(:symbols) AND date < :today
        ) t WHERE rn <= 30 ORDER BY symbol, rn
    """)
    with ENGINE.connect() as conn:
        df = pd.read_sql_query(query, conn, params={"symbols": symbols, "today": date.today().isoformat()})
    # Some numeric columns are stored as text in PostgreSQL
    for col in ["deliv_qty", "deliv_per", "last_price"]:
        df[col] = pd.to_numeric(df[col].str.strip(), errors="coerce")
    return {symbol: rows for symbol, rows in df.groupby("symbol")}, df.iloc[0:0]


def avg_back(s, n):
    """Mean of each row and the n-1 older rows (rows are newest first)."""
    return s.iloc[::-1].rolling(n).mean().iloc[::-1].round(1)

SMA_PERIODS = [5, 10, 15, 20, 30, 50, 100, 200]
# Columns saved to the hourly CSV
CSV_COLUMNS = ['Stock', 'dly_RTO', 'prchg%', 'qty_rto', 'High', 'cur_dly', 'Tval',
               'Tvol', 'LTP', 'Low', 'VWAP', 'prchg', 'Val1d', 'Vol1d', 'DlyAvg_10',
               'RsDt', 'RsDays', 'capTime',
               'NearSMA', 'NearSMA_pct', 'NearVal', 'NearVal_pct', 'NearVol', 'NearVol_pct']
TOP_N = 10  # Near* columns are filled for the top shortlisted stocks only

def sma_closes(symbols):
    """Last 200 completed closing prices per symbol, newest first."""
    query = text("""
        SELECT symbol, date, close_price FROM (
            SELECT *, row_number() OVER (PARTITION BY symbol ORDER BY date DESC) AS rn
            FROM nsestock_t WHERE symbol = ANY(:symbols) AND date < :today
        ) t WHERE rn <= :n ORDER BY symbol, date DESC
    """)
    with ENGINE.connect() as conn:
        df = pd.read_sql_query(query, conn, params={"symbols": list(symbols), "today": date.today().isoformat(),
                                                    "n": max(SMA_PERIODS)})
    df["close_price"] = pd.to_numeric(df["close_price"].astype(str).str.strip(), errors="coerce")
    return {s: g["close_price"].tolist() for s, g in df.groupby("symbol")}

def add_near_columns(shortlist: pd.DataFrame) -> pd.DataFrame:
    """For the top TOP_N rows (sorted by dly_RTO) add:
    NearSMA / NearSMA_pct  - the SMA (5..200 days) nearest to LTP and LTP's distance from it in %
    NearVal / NearVal_pct  - the 1/5/10/21-day average value Tval is nearest to and its Valchg*p
    NearVol / NearVol_pct  - the same for Tvol (negative % = nearing the average, positive = exceeding)
    Other rows keep empty values so the table keeps all its columns."""
    top = shortlist.head(TOP_N).reset_index(drop=True)
    if top.empty:
        return shortlist.assign(NearSMA=None, NearSMA_pct=None, NearVal=None, NearVal_pct=None,
                                NearVol=None, NearVol_pct=None)
    closes = sma_closes(top["Stock"])
    rows = []
    for stock, ltp in zip(top["Stock"], top["LTP"]):
        prices = closes.get(stock, [])
        gaps = {n: (ltp - sum(prices[:n]) / n) * 100 / (sum(prices[:n]) / n)
                for n in SMA_PERIODS if len(prices) >= n}
        if gaps:
            nearest = min(gaps, key=lambda n: abs(gaps[n]))
            rows.append({"NearSMA": nearest, "NearSMA_pct": round(gaps[nearest], 2)})
        else:
            rows.append({"NearSMA": None, "NearSMA_pct": None})
    top = pd.concat([top, pd.DataFrame(rows)], axis=1)
    for prefix, label in (("Valchg", "NearVal"), ("Volchg", "NearVol")):
        names = [f"{prefix}{n}p" for n in (1, 5, 10, 21)]
        nearest = top[names].abs().idxmin(axis=1)  # e.g. 'Valchg5p'
        top[label] = nearest.str.extract(r"(\d+)p$")[0].astype(float).astype("Int64")
        top[f"{label}_pct"] = [top.loc[i, c] for i, c in nearest.items()]
    return pd.concat([top, shortlist.iloc[TOP_N:]], ignore_index=True)


def dlyrto_cal_func(stock: str):
    """
    Process bhavcopy + 52-week data for a single stock.
    """
    # Define all column renames in one dictionary
    rename_map = {
        'turnover_lacs': 'Val_CR',
        'deliv_qty' : 'DlyQty',
        'deliv_per': 'DlyPct',
        'ttl_trd_qnty': 'Vol',
        'high_price': 'HiPr',
        'last_price': 'LTP',
        'avg_price': 'AvgPr',
        'symbol': 'Stock',
        'date': 'Date',
        'low_price': 'LoPr',
        'prev_close': 'PvPr',
        'close_price': 'ClPr'
    }

    hl_df = history.get(stock, no_history).rename(columns=rename_map).reset_index(drop=True)
    hl_df['DlyQty'] = hl_df['DlyQty'].astype(int)

    hl_df['Val_CR'] = round(hl_df['Val_CR'] / 100, 3)

    # Derived metrics
    hl_df['DlyAvg_10'] = avg_back(hl_df['DlyQty'], 10)
    #hl_df['DlyRto_10'] = round(hl_df['DlyQty'] / hl_df['DlyAvg_10'], 1)

    # Rolling averages
    periods = [1, 5, 10, 21]
    for period in periods:
        hl_df[f'VolAvg_{period}'] = avg_back(hl_df['Vol'], period)
        hl_df[f'ValAvg_{period}'] = avg_back(hl_df['Val_CR'], period)

    hl_df['Vol_lac'] = round(hl_df['Vol'] / 100000, 3)
    #specific_map = { 'Pr_chg_%': 'prchg%', 'DlyRto_10': 'dly_RTO', 'VolRto_10': 'qty_rto' }
    specific_map = { 'Pr_chg_%': 'prchg%'}
    
    # Reorder columns
     # --- Pattern-based rename: remove "Avg_" everywhere --- 
    hl_df.rename(columns=lambda c: c.replace("Avg_", ""), inplace=True)
    hl_df.rename(columns=specific_map, inplace=True)
    selcol = ['Stock',  'Date', 'HiPr', 'LoPr', 'LTP',
       'AvgPr', 'Val_CR', 'Vol', 'DlyQty', 'Vol1', 'Val1','Vol5', 'Val5','Dly10',
       'DlyPct', 'Vol10', 'Val10', 'Vol21', 'Val21', 
       'Vol_lac']
       
    hl_df = hl_df[selcol]
    #return hl_df
    return hl_df.head(1)

# List of c_values
c_values = [0.66, 0.79, 0.99, 1.33, 1.66, 1.99]
# Get the current hour
current_hour = datetime.now().hour
# Mapping hours to corresponding c_values
hour_to_c_value = {
    10: 0.66,
    11: 0.79,
    12: 0.99,
    13: 1.33,
    14: 1.66,
    15: 1.99
}

# Set the comparevalue based on the current hour
#comparevalue = hour_to_c_value.get(current_hour, "Default Value")
comparevalue = hour_to_c_value.get(current_hour, 2)
#comparevalue = 2
#indiceslist = ['allmarket_nonfno']
indiceslist = ['allmarket_nonfno', 'fno']
today = date.today()
# Subtract one day to get the previous date
#today = today - timedelta(days=2)

print ("Running the script please wait till the task is complete ..... ")

gethour = datetime.now().strftime("%Y-%m-%d-%H")
earn_path = os.path.join(BASE_DIR, "resultdate", "niftyallmarket_earnDate.csv")
#earn_path = "/Users/shail/Documents/Trading/resultdate/niftyallmarket_earnDate.csv"
earndf = pd.read_csv(earn_path) #/Users/shail/Documents/Trading/resultdate/niftyallmarket_earnDate.csv
earndf.loc[:, 'Date'] = pd.to_datetime(earndf['Date']).dt.date
earndf.loc[earndf['Date'].isna(), 'Date'] = today
dlylist = []
periods = [5, 10, 21, 66, 125, 252]
results = {}  # dictionary to hold DataFrames per index

for indices in indiceslist:
    print(f"Selecting stock from index {indices} with compare value {comparevalue} based on delivery ratio")
    query = f'SELECT * FROM onetime_hrly_{indices}'
    df_from_db = pd.read_sql_query(query, ENGINE).rename(columns=HOURLY_COLS)
    date_format = '%d-%b-%Y %H:%M:%S'

    df_from_db['Date'] = pd.to_datetime(df_from_db['Date'], format=date_format, errors='coerce')
    df_from_db['capTime'] = df_from_db['Date'].dt.strftime('%H:%M')
    inputfile = os.path.join(BASE_DIR, "NiftyStocks", indices)
    dlylist = []

    with open(inputfile, "r") as f:
        stocks = [line.strip() for line in f]
    history, no_history = load_history(stocks)

    for firm in stocks:
        try:
            #dfn = tadf[tadf['Stock'] == firm]
            dfn = dlyrto_cal_func(firm).copy()
            hrn = df_from_db[df_from_db['Stock'] == firm].copy()
            hrn.reset_index(drop=True, inplace=True)
            # Tvol is already in shares; Tvalue is in rupees, Val1..Val21 are in crores
            hrn['Tvalue_cr'] = hrn['Tvalue'] / 1e7
            resdf = earndf[earndf['Stock'] == firm]
            if dfn.shape[0] > 0:
                #fromtadf = dfn.reset_index(drop=True).sort_values(by=['Date'], ascending=False)
                alldf = hrn.copy()
                dly10_val = dfn['Dly10'].iloc[0] 
                vol10_val = dfn['Vol10'].iloc[0] 

                dlyratio = alldf.loc[0, 'cur_dly'] / dly10_val if dly10_val else 0
                traded_qty_rto = round((alldf.loc[0, 'Tvol']) / vol10_val, 2) if vol10_val else 0
                Valchg1p = round((hrn.loc[0,'Tvalue_cr'] - dfn.loc[0, 'Val1'])*100 / dfn.loc[0, 'Val1'], 2)
                Valchg5p = round((hrn.loc[0,'Tvalue_cr'] - dfn.loc[0, 'Val5'])*100 / dfn.loc[0, 'Val5'], 2)
                Valchg10p = round((hrn.loc[0,'Tvalue_cr'] - dfn.loc[0, 'Val10'])*100 / dfn.loc[0, 'Val10'], 2)
                Valchg21p = round((hrn.loc[0,'Tvalue_cr'] - dfn.loc[0, 'Val21'])*100 / dfn.loc[0, 'Val21'], 2)
                Volchg1p = round((hrn.loc[0,'Tvol'] - dfn.loc[0, 'Vol1'])*100 / dfn.loc[0, 'Vol1'], 2)
                Volchg5p = round((hrn.loc[0,'Tvol'] - dfn.loc[0, 'Vol5'])*100 / dfn.loc[0, 'Vol5'], 2)
                Volchg10p = round((hrn.loc[0,'Tvol'] - dfn.loc[0, 'Vol10'])*100 / dfn.loc[0, 'Vol10'], 2)
                Volchg21p = round((hrn.loc[0,'Tvol'] - dfn.loc[0, 'Vol21'])*100 / dfn.loc[0, 'Vol21'], 2)
                
                #hl_df['ValChg%_10'] = round((hl_df['Val_CR'] - hl_df[f'ValAvg_{period}']) * 100 / hl_df[f'ValAvg_{period}'], 2)
                
                resultdate = resdf.iloc[0, 1]
                ResInDays = resdf.iloc[0, 1] - today
                if dlyratio >= comparevalue:
                    alldf['pRange'] = alldf['High'] - alldf['Low']
                    dlylist.append((
                        firm, round(dlyratio, 2), round(alldf.loc[0, 'PrChgP'], 2), traded_qty_rto,
                        alldf.loc[0, 'High'], alldf.loc[0, 'cur_dly'],
                        round(alldf.loc[0, 'Tvalue_cr'], 3), alldf.loc[0, 'Tvol'], alldf.loc[0, 'LTP'],
                        alldf.loc[0, 'Low'], alldf.loc[0, 'VWAP'], alldf.loc[0, 'PrChg'],
                        dfn['Val_CR'].iloc[0],dfn['Vol'].iloc[0],dfn['Dly10'].iloc[0]
                        , resultdate, ResInDays, alldf.loc[0, 'capTime'] , Valchg1p, Volchg1p, Valchg5p, Volchg5p,Valchg10p ,Volchg10p, Valchg21p, Volchg21p
                    ))
        except Exception as e:
            print(f"Error processing data for {firm}: {str(e)}")
            pass

    dlydf = pd.DataFrame(dlylist, columns=[
        "Stock", "dly_RTO", "prchg%", "qty_rto", "High", "cur_dly",
        "Tval", "Tvol", "LTP", "Low", "VWAP", "prchg", "Val1d", "Vol1d",
        "DlyAvg_10", "RsDt", "RsDays", "capTime", "Valchg1p", "Volchg1p", "Valchg5p", "Volchg5p", "Valchg10p", "Volchg10p", "Valchg21p", "Volchg21p"
    ])
    dlydf_out = dlydf.sort_values(by='dly_RTO', ascending=False)
    dlydf_out = add_near_columns(dlydf_out)

    # Store in dictionary with index name as key
    results[indices] = dlydf_out

    # Save only the shortlisted stocks (skipped when the dashboard imports this file)
    if __name__ == "__main__":
        out_dir = os.path.join(os.path.expanduser("~"), "shortlist", "hourly")
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir,
                                f"shortlisted_{indices}-{starttime.strftime('%Y-%m-%d-%H-%M')}.csv")
        dlydf_out[CSV_COLUMNS].to_csv(out_path, index=False)
        print(f"Saved {len(dlydf_out)} shortlisted stocks to {out_path}")

    #print(dlydf_out.head(10))
    print("\n")
fno_df = results.get("fno", pd.DataFrame()) 
fno_df.reset_index(drop=True, inplace=True)
nonfno_df = results.get("allmarket_nonfno", pd.DataFrame())
nonfno_df.reset_index(drop=True, inplace=True)
# After loop you can access each DataFrame by its index name
print("****************** Task Completed! *********************")
for idx, df in results.items():
    print(f"Total shortlisted stock for Index {idx}: {df.shape[0]} for compare value {comparevalue}")
    #print (df.head(10))

print("\2\n"+" ******************  Task Completed! ********************* ")
endtime = datetime.now()
print (f'Task completed at {endtime}')

