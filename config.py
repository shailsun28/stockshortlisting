"""
Machine-independent paths, shared by every script in this repo.

Works unchanged on the Mac mini (/Users/shail/...) and the Azure VM (/home/shail/...):
  BASE_DIR    -> the folder this file lives in (wherever the repo is cloned)
  BASE_DIR_db -> ~/db  (the db folder in the current user's home directory)

To use different locations on one machine, set environment variables there
instead of editing code (e.g. in ~/.zshrc / ~/.bashrc, or at the top of crontab):
  export STOCK_BASE_DIR=/some/other/path
  export STOCK_DB_DIR=/some/other/db
"""
import os

BASE_DIR = os.environ.get("STOCK_BASE_DIR", os.path.dirname(os.path.abspath(__file__)))
BASE_DIR_db = os.environ.get("STOCK_DB_DIR", os.path.join(os.path.expanduser("~"), "db"))
