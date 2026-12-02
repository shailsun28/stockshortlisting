from concurrent.futures import ThreadPoolExecutor
from tqdm import tqdm
from datetime import datetime
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import requests
import pandas as pd
import time
import os

from config import BASE_DIR, BASE_DIR_db  # machine-specific paths, see config.py
print (f'Task started at {datetime.now()} ..')
# Getting Result
def fetch_stock_data(stock):
    main_url = 'https://www.nseindia.in'
    #main_url = f"https://www.nseindia.com/get-quotes/equity?symbol={stock}"
    #api = f'https://www.nseindia.com/api/corp-info?symbol={stock}&corpType=eventcalender&market=equities'
    api = f'https://www.nseindia.in/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpEventCalender&symbol={stock}&marketApiType=equities'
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
    finaldata = None  # Initialize finaldata to None

    try:
        session.get(main_url, headers=headers)
        time.sleep(1)
        response = session.get(api, headers=headers)
        #time.sleep(1)
        response.raise_for_status()

        data = response.json()
        if len(data) > 0:
            #indexneed = len(data) - 1
            finaldata = [stock, data[0]['bm_date'], data[0]['bm_dt'], data[0]['bm_purpose'],data[0]['bm_timestamp']]
        else:
            print(f'Event calendar has no data for {stock}')
            finaldata = [stock, None, None, None, None]  # Handle cases with no data

    except requests.exceptions.RequestException as e:
        print(f'An error occurred: {e} stockname: {stock}')
        finaldata = [stock, None, None, None, None]  # Handle request errors
        pass

    return finaldata

if __name__ == "__main__":
    starttime = datetime.now()
    print(" ######## Task Started  at ...   ", starttime)
    
    #indiceslist = ['smallcap50', 'FNO']
    indiceslist = ['niftyallmarket']
    gethour = datetime.now().strftime("%Y-%m-%d-%H")
    
    for indices in indiceslist:
        #inputfile = '/Users/shail/Documents/Trading/NiftyStocks/' + indices
        inputfile = os.path.join(BASE_DIR, "NiftyStocks", indices)
        calout = os.path.join(BASE_DIR, "resultdate" , f"{indices}_earnDate.csv")
        print (calout)
        results = []
        
        with open(inputfile, "r") as f:
            #stocks = f.readlines()
            stocks = [item.strip().replace("&", "%26") for item in f if item.strip()]
        
        #stocks = [item.strip() for item in stocks]
        #stocks = [line.strip() for line in stocks]
        
        with ThreadPoolExecutor() as executor:
            results = list(tqdm(executor.map(fetch_stock_data, stocks), total=len(stocks)))
        
        hourlydf = pd.DataFrame(results, columns=["Stock", "Date", "Time", "Purpose","AnnounceDate"])
        # Replace '%26' with '&' in the 'Stock' column
        hourlydf['Stock'] = hourlydf['Stock'].replace('%26', '&', regex=True)
        hourlydf.to_csv(calout, index=False, mode='w', header=True)
        print(hourlydf.head(10))
    
    print(" ******************  Task Completed! ********************* at ", datetime.now().strftime("%Y-%m-%d-%H-%M"))
    endtime = datetime.now()
    print(f"The file is stored at {calout} and total time taken is {endtime - starttime}")
