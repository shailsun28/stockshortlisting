# This script to compare current delivery value for hourly collected data from web and stored to db. The compare value is also called from with sma and vol change data.
from tqdm import tqdm
import numpy as np
from datetime import date, timedelta, datetime
import pandas as pd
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
#query = f"SELECT * FROM sma_vol where Date = '{today}'"
query = "SELECT * FROM sma_vol WHERE Date IN (SELECT MAX(Date) FROM sma_vol GROUP BY Stock) ORDER BY Date desc"
#query = f"SELECT * FROM sma_vol order by Date desc Limit 1"
tadf = pd.read_sql_query(query, ENGINE).rename(columns={
    "stock": "Stock", "date": "Date", "val_cr": "Val_CR", "vol": "Vol",
    "dlyavg_10": "DlyAvg_10", "volavg_10": "VolAvg_10"})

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

    for firm in stocks:
        try:
            dfn = tadf[tadf['Stock'] == firm]
            hrn = df_from_db[df_from_db['Stock'] == firm]
            resdf = earndf[earndf['Stock'] == firm]
            if dfn.shape[0] > 0:
                fromtadf = dfn.reset_index(drop=True).sort_values(by=['Date'], ascending=False)
                alldf = hrn.reset_index(drop=True)
                dly_avg = fromtadf.loc[0, 'DlyAvg_10']
                dlyratio = alldf.loc[0, 'cur_dly'] / dly_avg if dly_avg else 0
                vol_avg_10 = fromtadf.loc[0, 'VolAvg_10']
                traded_qty_rto = round(alldf.loc[0, 'Tvol'] / vol_avg_10, 2) if vol_avg_10 else 0
                resultdate = resdf.iloc[0, 1]
                ResInDays = resdf.iloc[0, 1] - today
                if dlyratio >= comparevalue:
                    alldf['pRange'] = alldf['High'] - alldf['Low']
                    dlylist.append((
                        firm, round(dlyratio, 2), round(alldf.loc[0, 'PrChgP'], 2), traded_qty_rto,
                        alldf.loc[0, 'High'], alldf.loc[0, 'cur_dly'], alldf.loc[0, 'cur_trd_qty'],
                        alldf.loc[0, 'Tvalue'], alldf.loc[0, 'Tvol'], alldf.loc[0, 'LTP'],
                        alldf.loc[0, 'Low'], alldf.loc[0, 'VWAP'], alldf.loc[0, 'PrChg'],
                        alldf.loc[0, 'pRange'], fromtadf.loc[0, 'Val_CR'], fromtadf.loc[0, 'Vol'],
                        fromtadf.loc[0, 'DlyAvg_10'], resultdate, ResInDays, alldf.loc[0, 'capTime']
                    ))
        except Exception as e:
            print(f"Error processing data for {firm}: {str(e)}")
            pass

    dlydf = pd.DataFrame(dlylist, columns=[
        "Stock", "dly_RTO", "prchg%", "qty_rto", "High", "cur_dly", "cur_trd_qty",
        "Tval", "Tvol", "LTP", "Low", "VWAP", "prchg", "pRange", "Val_CR", "Vol",
        "DlyAvg_10", "RsDt", "RsDays", "capTime"
    ])
    dlydf_out = dlydf.sort_values(by='dly_RTO', ascending=False)

    # Store in dictionary with index name as key
    results[indices] = dlydf_out

    #print(dlydf_out.head(10))
    print("\n")
fno_df = results.get("fno", pd.DataFrame()) 
nonfno_df = results.get("allmarket_nonfno", pd.DataFrame())
# After loop you can access each DataFrame by its index name
print("****************** Task Completed! *********************")
for idx, df in results.items():
    print(f"Total shortlisted stock for Index {idx}: {df.shape[0]} for compare value {comparevalue}")
    print(df.shape)
    print (f"Displaying top 10 order by dly_RTO")
    print (df.head(10))

print("\2\n"+" ******************  Task Completed! ********************* ")
endtime = datetime.now()
print (f'Task completed at {endtime}')







