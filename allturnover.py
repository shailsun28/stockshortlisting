"""Retired from cron: grand_total, cm_total and fno_total are now written by marketstats_min.py
from the same getMarketTurnoverSummary call it makes for the mintov_* tables, so NSE is
asked once every 2 minutes instead of twice.

Running this file by hand still works: it runs marketstats_min.py, which saves the mintov_*
tables and the three totals tables (same columns and units as before).
"""
import sys

import marketstats_min

if __name__ == "__main__":
    sys.argv = sys.argv[:1]  # marketstats_min parses its own options
    sys.exit(marketstats_min.main())
