import pandas as pd
import sqlite3
from datetime import date, timedelta, datetime
import os
from config import BASE_DIR, BASE_DIR_db  # machine-specific paths, see config.py

starttime = datetime.now()
print(f"Caculating Simple Moving Average and Volume and Value change, Please wait .......")
today = date.today()
#oday = today - timedelta(1)
db_path = os.path.join(BASE_DIR_db, "fullbhavcopy.db")
conn = sqlite3.connect(db_path) #db connection to bhav copy

# Technicals calculated database path and connection
tadb_path = os.path.join(BASE_DIR_db, "TA_Stock.db")
ta_conn = sqlite3.connect(tadb_path, timeout=10.0) # db connection to TA db
#query = "SELECT * FROM nsestock_t"
#eqdf1 = pd.read_sql_query(query, conn)
#conn.close()

# 52w high log file
df1 = pd.read_csv(os.path.join(BASE_DIR, "52weekhl", "52_wk_High_low.csv"))
rename_hl = {'Adjusted_52_Week_High': '52WH', 'Adjusted_52_Week_Low': '52WL'}
df1.rename(columns=rename_hl, inplace=True)
periods = [1, 5, 10, 21, 50 ,66, 96, 125, 190, 252]
talist = []

# Input file path. niftyallmarket
inputfile = os.path.join(BASE_DIR, "NiftyStocks", "niftyallmarket")
#inputfile = '/Users/shail/stockshortlisting/NiftyStocks/niftyallmarket_symbol' # This file is without %26 not replacing &
print ('select file to udpate db', inputfile)
#inputfile = '/Users/shail/Documents/Trading/NiftyStocks/niftyallmarket_symbol'
with open(inputfile, "r") as f:
    stocks = f.readlines()

for stock in stocks:
    stock = stock.strip()  # Remove any leading/trailing whitespace/newlines
    #print(stock)
    #query = f"SELECT * FROM nsestock_t WHERE SYMBOL = '{stock}'"
    query = f"SELECT * FROM nsestock_t WHERE SYMBOL = '{stock}' ORDER BY Date DESC LIMIT 253"
    #query = f"SELECT * FROM nsestock_t WHERE SYMBOL = 'INFY'"
    # query = f"SELECT * FROM nsestock_t WHERE SYMBOL = '{stock}' LIMIT 253"
    #print(query)
    hl_df = pd.read_sql_query(query, conn)
    #conn.close()
    #hl_df = eqdf1[eqdf1['SYMBOL']== stock].head(253)
    #hl_df = tadf[tadf['SYMBOL'] == stock].copy()  # Using copy to avoid SettingWithCopyWarning
    #print(hl_df.SYMBOL)
    hl_df['DELIV_QTY']= hl_df['DELIV_QTY'].astype(float)
    hl_df.rename(columns={'TURNOVER_LACS': 'Val_CR', 'TTL_TRD_QNTY': 'Vol', 'HIGH_PRICE': 'HiPr', 'LAST_PRICE': 'LTP', 'AVG_PRICE': 'AvgPr'}, inplace=True)
    hl_df['Val_CR'] = round(hl_df['Val_CR'] / 100,3)
    hl_df = pd.merge(hl_df, df1[['SYMBOL', '52WH', '52WL']], on='SYMBOL', how='left')
    # Select the first 205 rows
    #hl_df = hl_df.head(205)
    #print(hl_df.shape)
    hl_df['DlyAvg_10'] = round(hl_df['DELIV_QTY'].rolling(window=10, min_periods=10).mean().shift(-10), 1)
    hl_df['DlyRto_10'] = round(hl_df['DELIV_QTY'] / hl_df['DlyAvg_10'], 1)
    hl_df['Pr_chg'] = round(hl_df['CLOSE_PRICE'] - hl_df['PREV_CLOSE'], 2)
    hl_df['Pr_chg_%'] = round((hl_df['CLOSE_PRICE'] - hl_df['PREV_CLOSE']) * 100 / hl_df['PREV_CLOSE'], 2)
    hl_df['LO52WNr%'] = round((hl_df['CLOSE_PRICE'] - hl_df['52WL']) * 100 / hl_df['52WL'], 2)
    hl_df['HI52WNr%']= round((hl_df['52WH'] - hl_df['CLOSE_PRICE']) * 100 / hl_df['52WH'], 2)
    for period in periods:
        hl_df[f'SMA_{period}'] = round(hl_df['CLOSE_PRICE'].rolling(window=period, min_periods=period).mean().shift(-period), 1)
        hl_df[f'VolAvg_{period}'] = round(hl_df['Vol'].rolling(window=period, min_periods=period).mean().shift(-period), 1)
        hl_df[f'ValAvg_{period}'] = round(hl_df['Val_CR'].rolling(window=period, min_periods=period).mean().shift(-period), 1)
        hl_df.loc[:, f'ValChg%_Avg_{period}'] = round((hl_df['Val_CR'] - hl_df[f'ValAvg_{period}']) * 100 / hl_df[f'ValAvg_{period}'], 2)
        hl_df.loc[:, f'VolChg%_Avg_{period}'] = round((hl_df['Vol'] - hl_df[f'VolAvg_{period}']) * 100 / hl_df[f'VolAvg_{period}'], 2)
    hl_df['VolRto_10'] = round(hl_df['Vol'] / hl_df['VolAvg_10'], 1)
    hl_df.fillna(0, inplace=True)
    talist.append(hl_df)
df = pd.concat(talist)

df['Vol_lac'] = round(df['Vol']/100000, 3)
#rename_col = {'SYMBOL': 'Stock', 'DATE': 'Date'}
rename_col = {'SYMBOL': 'Stock', 'DATE': 'Date','LOW_PRICE':'LoPr','PREV_CLOSE':'PvPr', 'CLOSE_PRICE':'ClPr'}
df.rename(columns=rename_col, inplace=True)

reorder_col = ['Stock', 'Date','DlyRto_10','Pr_chg_%','VolRto_10', 'LTP', 'AvgPr', 'HiPr', 'HI52WNr%', 'LO52WNr%', '52WH', '52WL', 'Vol_lac', 'Val_CR', 'ClPr', 'PvPr',
       'LoPr','SMA_5','SMA_10','SMA_21','SMA_50','SMA_66','SMA_96','SMA_125','SMA_190','SMA_252',
       'NO_OF_TRADES', 'DELIV_QTY', 'DELIV_PER', 'DlyAvg_10',
       'Pr_chg','OPEN_PRICE', 'ValChg%_Avg_1', 'VolChg%_Avg_1',
       'ValChg%_Avg_5', 'VolChg%_Avg_5',
       'ValChg%_Avg_10', 'VolChg%_Avg_10',
       'ValChg%_Avg_21', 'VolChg%_Avg_21',
       'ValChg%_Avg_50', 'VolChg%_Avg_50',
       'ValChg%_Avg_66', 'VolChg%_Avg_66',
       'ValChg%_Avg_96', 'VolChg%_Avg_96', 
       'ValChg%_Avg_125', 'VolChg%_Avg_125',
       'ValChg%_Avg_190', 'VolChg%_Avg_190',
       'ValChg%_Avg_252', 'VolChg%_Avg_252','VolAvg_252', 'ValAvg_252','VolAvg_190', 'ValAvg_190', 'VolAvg_125', 'ValAvg_125', 'VolAvg_96', 'ValAvg_96', 'VolAvg_66', 'ValAvg_66', 
       'VolAvg_50', 'ValAvg_50', 'VolAvg_21', 'ValAvg_21', 'VolAvg_10', 'ValAvg_10', 'VolAvg_5', 'ValAvg_5']
df = df[reorder_col]
dfn = df[df['Date'] == str(today)]
#dfn.to_sql('sma_vol', ta_conn, if_exists='append', index=False)
df.to_sql('sma_vol', ta_conn, if_exists='replace', index=False)
# Write updated DataFrame back to the table in the database
#updated_df.to_sql('sma_vol', conn, if_exists='replace', index=False)
conn.close()
ta_conn.close()
endtime = datetime.now()
print(f"The total time taken is {endtime - starttime} and completed at {endtime}")
print("\2\n")
print(f"The output is stored at {tadb_path} and total rows are {df.shape[0]}")

