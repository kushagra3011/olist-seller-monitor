"""
run_queries.py - Step 2 of the Seller Health Monitor.

Runs every .sql file in the sql/ folder against olist.db, prints the first
rows of each result, and saves each full result as a CSV in outputs/.

Run it from the project folder (after load.py):
    python run_queries.py
"""

import sqlite3
from pathlib import Path

import pandas as pd

DB_PATH = Path("olist.db")
SQL_DIR = Path("sql")
OUT_DIR = Path("outputs")

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 20)


def main() -> None:
    if not DB_PATH.exists():
        raise SystemExit("olist.db not found. Run 'python load.py' first.")

    OUT_DIR.mkdir(exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        for sql_file in sorted(SQL_DIR.glob("*.sql")):
            df = pd.read_sql_query(sql_file.read_text(encoding="utf-8"), conn)
            df.to_csv(OUT_DIR / f"{sql_file.stem}.csv", index=False)

            print("=" * 100)
            print(f"{sql_file.name}  ({len(df):,} rows)")
            print("-" * 100)
            print(df.head(10).to_string(index=False))
            print()

    print(f"Full results saved as CSV files in the '{OUT_DIR}' folder.")


if __name__ == "__main__":
    main()
