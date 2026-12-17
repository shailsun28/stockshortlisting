"""Bank Nifty stocks, equity + nearest stock future, into table niftybank.

Runs on the odd minutes only. On the even minutes eqfnofetchorder.py fetches every
F&O stock (the banks included) and writes these same niftybank rows from that one
fetch, so NSE is not asked for the same 14 stocks twice in a minute.
The fetching and the row layout live in eqfnofetchorder.py, shared by both.
"""
from datetime import datetime

from eqfnofetchorder import BANK_LIST, fetch_all, print_elapsed, read_list, save_banks

if __name__ == "__main__":
    starttime = datetime.now()
    print(f"* Task started at {starttime} *****")
    banks = read_list(BANK_LIST)
    results = fetch_all(banks)
    save_banks(results, banks, starttime)
    print(f"***** Script completed successfully: {len(results)} of {len(banks)} stocks *****")
    print_elapsed(starttime)
