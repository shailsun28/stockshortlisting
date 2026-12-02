from concurrent.futures import ThreadPoolExecutor
from tqdm import tqdm
from datetime import datetime
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import requests
import pandas as pd
import sqlite3
import time
import os

from config import BASE_DIR, BASE_DIR_db  # machine-specific paths, see config.py

# Getting hourly data from NSE webpage
def fetch_stock_data(stock):
    main_url = 'https://www.nseindia.in'
    # 'stock' is already URL-encoded when read from the file
    api_url = f'https://www.nseindia.in/api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolData&marketType=N&series=EQ&symbol={stock}'
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
                      'Chrome/91.0.4472.124 Safari/537.36',
        'Referer': 'https://www.nseindia.in', 
        'Accept': 'application/json, text/plain, */*',
        'Accept-Language': 'en-US,en;q=0.5'
    }

    session = requests.Session()
    retry = Retry(
        total=2,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"]
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)

    try:
        # Added timeout=10 so a hanging connection won't freeze the thread
        session.get(main_url, headers=headers, timeout=10)
        time.sleep(1)
        response = session.get(api_url, headers=headers, timeout=10)
        response.raise_for_status()

        # Guard against non-JSON responses (e.g., NSE HTML error/block page)
        try:
            data = response.json()
        except ValueError:
            print(f"Invalid JSON received for {stock}. Skipping.")
            return None

        # Guard against missing or empty 'equityResponse'
        equity_list = data.get('equityResponse') if isinstance(data, dict) else None
        if not equity_list or not isinstance(equity_list, list):
            print(f"No data returned in API for {stock}. Skipping.")
            return None

        data2 = equity_list[0] or {}
        # Using 'or {}' guards against keys explicitly set to None/null in JSON
        trade_info = data2.get('tradeInfo') or {}
        meta_data = data2.get('metaData') or {}

        ttime = datetime.now().strftime('%H:%M:%S')
        Tvol = trade_info.get('totalTradedVolume') or 0
        Tvalue = trade_info.get('totalTradedValue') or 0
        qty_traded = trade_info.get('quantitytraded') or 0
        qtyDiff = Tvol - qty_traded

        finaldata = [
            stock,
            data2.get('lastUpdateTime', None),
            ttime,
            Tvalue,
            Tvol,
            qtyDiff,
            qty_traded,
            trade_info.get('deliveryquantity') or 0,
            trade_info.get('lastPrice') or 0,
            meta_data.get('open') or 0,
            meta_data.get('dayHigh') or 0,
            meta_data.get('dayLow') or 0,
            meta_data.get('averagePrice') or 0,
            meta_data.get('pChange') or 0,
            meta_data.get('change') or 0
        ]
        return finaldata

    except requests.exceptions.RequestException as e:
        print(f"Network/HTTP error for {stock}: {e}. Skipping.")
        return None
    except Exception as e:
        print(f"Unexpected error processing {stock}: {e}. Skipping.")
        return None
    finally:
        session.close()

if __name__ == "__main__":
    starttime = datetime.now()
    indiceslist = ['fno', 'allmarket_nonfno']
    hrdb_path = os.path.join(BASE_DIR, "nsehourly.db")
    hr_conn = sqlite3.connect(hrdb_path)
    ot_path = os.path.join(BASE_DIR_db, "onetimehourly.db")
    ot_conn = sqlite3.connect(ot_path)

    for indices in indiceslist:
        inputfile = os.path.join(BASE_DIR, "NiftyStocks", indices)
        print(f'Fetching data for index {indices}')
        hourlypath = os.path.join(BASE_DIR, "shortlist", "hourly", f"hourlyweb_{indices}-{datetime.now().strftime('%Y-%m-%d-%H-%M')}.csv")
        
        with open(inputfile, "r") as f:
            # Skip blank lines and encode '&'
            stocks = [item.strip().replace("&", "%26") for item in f if item.strip()]

        with ThreadPoolExecutor(max_workers=9) as executor:
            raw_results = list(tqdm(executor.map(fetch_stock_data, stocks), total=len(stocks)))

        # Filter out None results (stocks that failed or had no data)
        results = [r for r in raw_results if r is not None]

        if not results:
            print(f"No valid data fetched for {indices}. Skipping file/DB export.")
            continue

        columns = ["Stock", "Date", "Runtime", "Tvalue", "Tvol", "qtyDiff", "cur_trd_qty", "cur_dly", "LTP", "Open", "High", "Low", "VWAP", "PrChgP", "PrChg"]
        hourlydf = pd.DataFrame(results, columns=columns)
        hourlydf.fillna(0, inplace=True)

        # Restore '&' for clean storage in CSV and DB
        hourlydf['Stock'] = hourlydf['Stock'].str.replace("%26", "&", regex=False)
        hourlydf.to_csv(hourlypath, index=False)
        hourlydf.to_sql(f'hrly_{indices}', hr_conn, if_exists='append', index=False)
        print(f'Data appended to nsehourly.db successfully')
        hourlydf.to_sql(f'hrly_{indices}', ot_conn, if_exists='replace', index=False)
        print(f'Data replaced to onetimehourly.db successfully for the current hour')

    hr_conn.close()
    ot_conn.close()

    endtime = datetime.now()
    print(f"Task completed at {endtime.strftime('%H:%M:%S')} and time taken to complete the task is {str(endtime - starttime)}")
    print(f"The output file in csv format is stored at {hourlypath} and exported to db")
