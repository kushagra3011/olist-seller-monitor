"""
ask.py - try any SQL query against olist.db and see the result.

Two ways to use it, from the project folder:
    python ask.py sql/04_delay_vs_review.sql      (run a saved .sql file)
    python ask.py "SELECT COUNT(*) FROM sellers"   (run a query you type)
"""

import sqlite3
import sys
from pathlib import Path

import pandas as pd

if len(sys.argv) < 2:
    raise SystemExit('Usage: python ask.py "SELECT ..."   or   python ask.py sql/file.sql')

arg = sys.argv[1]
query = Path(arg).read_text(encoding="utf-8") if arg.endswith(".sql") else arg

with sqlite3.connect("olist.db") as conn:
    df = pd.read_sql_query(query, conn)

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 20)
print(df.head(25).to_string(index=False))
print(f"\n({len(df):,} rows)")
