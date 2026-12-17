import pandas as pd
import os
import requests
import pgstore  # PostgreSQL 'marketdata' tables
from pandas import json_normalize
from datetime import datetime, timedelta

# --- CONFIGURATION ---
from config import BASE_DIR, BASE_DIR_db  # machine-specific paths, see config.py

MAIN_URL = 'https://www.nseindia.com'
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Referer': MAIN_URL
}

def get_data_from_url(url):
    """
    Optimized session handler: Initializes session, fetches JSON, 
    and returns a normalized DataFrame.
    """
    with requests.Session() as s:
        # NSE requires visiting the home page first to set cookies
        s.get(MAIN_URL, headers=HEADERS, timeout=10)
        resp = s.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        df = json_normalize(data['data'], sep='_')
        # Return cleaned DF (drop all-zero columns)
        return df.loc[:, (df != 0).any(axis=0)]

def fetch_cm_data(year, month):
    """Handles CM Market API logic"""
    short_yr = str(year)[-2:]
    mn = month
    #mn = month.upper()
    api = f'https://www.nseindia.com/api/historicalOR/cm/tbg/daily?month={mn}&year={short_yr}'
    
    df = get_data_from_url(api)
    renaming = {
        'data_F_TIMESTAMP':'Date', 'data_CDT_NOS_OF_SECURITY_TRADES': 'Trdstocks',
        'data_CDT_NOS_OF_TRADES': 'NoTrades', 'data_CDT_TRADES_QTY': 'Tvol',
        'data_CDT_TRADES_VALUES' : 'Tval'
    }
    df = df.rename(columns=renaming)
    df['Date'] = pd.to_datetime(df['Date'], format='%d-%b-%Y')
    #df['Date'] = pd.to_datetime(df['Date'], format='%Y-%m-%d')
    df['Avg'] = round((df['Tval'] * 100) / (df['Tvol']), 2)
    cm_cols = ['Date', 'Trdstocks', 'NoTrades','Tval', 'Tvol', 'Avg']
    df = df[cm_cols].copy()
    df['Date'] = df['Date'].dt.strftime('%Y-%m-%d')
    #df['Date'] = df['Date'].strftime('%Y-%m-%d')
    return df

def fetch_fno_data(year, month):
    """Handles F&O Market API logic"""
    long_yr = str(year)
    #mn = month.upper()
    mn = month
    #api = f'https://www.nseindia.com/api/historicalOR/fo/tbg/daily?month={mn}&year={long_yr}'
    api = f'https://www.nseindia.com/api/historicalOR/fo/tbg/daily?month={mn}&year={long_yr}'
    df = get_data_from_url(api)
    renaming = {
        'data_date':'Date','data_F&O_Total_QTY':'fnoTvol','data_F&O_Total_VAL':'fnoTval',
        'data_TOTAL_TRADED_PREM_VAL':'TpremVal', 'data_Stock_Futures_VAL':'eqFuval', 
        'data_Stock_Futures_QTY':'eqFuvol', 'data_F&O_Total_PREM_VAL':'fnoPremval',
        'data_F&O_Total_PUT_CALL_RATIO':'fnoPCR', 'data_Index_Options_VAL':'idxOpval',
        'data_Index_Options_QTY':'idxOpvol', 'data_Index_Options_PREM_VAL':'idxOppremval',
        'data_Index_Options_PUT_CALL_RATIO':'idxOpPCR', 'data_Index_Futures_VAL':'IdxFuVal',
        'data_Index_Futures_QTY':'idxFuvol', 'data_Stock_Options_VAL':'eqOpval',
        'data_Stock_Options_QTY':'eqOpvol', 'data_Stock_Options_PREM_VAL':'eqOppremval',
        'data_Stock_Options_PUT_CALL_RATIO':'eqOpPCR'
    }
    df = df.rename(columns=renaming)
    df['Date'] = pd.to_datetime(df['Date'], format='%d-%b-%Y')
    fno_cols = ['Date', 'idxFuvol', 'IdxFuVal', 'eqFuvol', 'eqFuval', 'idxOpvol', 
                'idxOpval', 'idxOppremval', 'idxOpPCR', 'eqOpvol', 'eqOpval', 
                'eqOppremval', 'eqOpPCR', 'fnoTvol', 'fnoTval', 'TpremVal', 'fnoPCR']
    df = df[fno_cols].copy()
    df['Date'] = df['Date'].dt.strftime('%Y-%m-%d')
    #df['Date'] = pd.to_datetime(df['Date'], format='%d-%b-%Y')
    #df['Date'] = df['Date'].strftime('%Y-%m-%d')
    return df

def saved_dates(table):
    """Dates already in a table, as 'YYYY-MM-DD' strings."""
    from sqlalchemy import text
    from db_reader import ENGINE
    with ENGINE.connect() as conn:
        return {str(r[0])[:10] for r in conn.execute(text(f'SELECT DISTINCT date FROM "{table}"'))}


def months_to_check(now):
    """Current month, plus the previous one in the first week (its last days may still be missing)."""
    months = [(now.year, now.strftime('%b'))]
    if now.day <= 7:
        prev = now.replace(day=1) - timedelta(days=1)
        months.insert(0, (prev.year, prev.strftime('%b')))
    return months


def update(table, fetch, now):
    """Save every date NSE has that the table is missing, plus today's row (refreshed)."""
    today_str = now.strftime('%Y-%m-%d')
    have = saved_dates(table)
    for year, mn in months_to_check(now):
        try:
            data = fetch(year, mn)
        except Exception as e:
            print(f"! {table}: could not fetch {mn} {year}: {e}")
            continue
        new = data[~data['Date'].isin(have) | (data['Date'] == today_str)]
        if new.empty:
            print(f"  {table}: {mn} {year} up to date (NSE has up to {data['Date'].max()})")
            continue
        pgstore.save(new, table)
        print(f"✓ {table}: saved {len(new)} day(s) from {mn} {year}: {', '.join(sorted(new['Date']))}")


# Day-on-day change columns added to cm_growth: <col>_chg = today - previous trading day,
# <col>_pct = that change as % of the previous day (rounded to 2 decimals).
CHANGE_COLS = {'cm_growth': ['tval', 'tvol', 'notrades']}


def add_daily_changes(table):
    """Recompute the change columns for the whole table and save it back.

    pgstore.save replaces whole rows, so the full rows are written, not only the new
    columns. Recomputing everything (a few hundred rows) also fills rows that other
    scripts (backfill_daily.py, cmfno_growth_mulmonths.py) add without these columns.
    """
    from db_reader import ENGINE
    df = pd.read_sql(f'SELECT * FROM "{table}"', ENGINE)
    if df.empty:
        return
    df = df.sort_values('date').reset_index(drop=True)
    for col in CHANGE_COLS[table]:
        values = pd.to_numeric(df[col], errors='coerce')
        prev = values.shift(1)
        chg = values - prev
        df[f'{col}_chg'] = chg.round(2) if col != 'notrades' else chg.astype('Int64')
        df[f'{col}_pct'] = (chg * 100 / prev.where(prev != 0)).round(2)
    pgstore.save(df, table)
    last = df.iloc[-1]
    print(f"✓ {table}: daily changes updated for {len(df)} rows; {last['date']}: "
          + ", ".join(f"{c} {last[f'{c}_chg']:+} ({last[f'{c}_pct']:+}%)" for c in CHANGE_COLS[table]))


# --- MAIN EXECUTION ---
if __name__ == "__main__":
    now = datetime.now()
    print(f"\n--- cm_fno_growth_daily {now:%Y-%m-%d %H:%M} ---")
    update('cm_growth', fetch_cm_data, now)
    add_daily_changes('cm_growth')
    update('fno_growth', fetch_fno_data, now)
    # NSE publishes the F&O day later than the cash market; a day it has not published yet
    # is picked up by the next run.
    print("*** Successfully complete the Task ***")
