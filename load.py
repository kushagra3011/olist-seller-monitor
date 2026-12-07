"""
load.py - Step 1 of the Seller Health Monitor.

Reads the 9 Olist CSV files from the data/ folder and loads them into a
single SQLite database file (olist.db) with short, clean table names,
indexes for fast joins, and a quick sanity check at the end.

Run it from the project folder:
    python load.py
"""

import sqlite3
import sys
import time
from pathlib import Path

import pandas as pd

# Folder that holds the CSVs, and the database file we create.
# You can pass a different data folder: python load.py path/to/data
DATA_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data")
DB_PATH = Path("olist.db")

# CSV file name  ->  table name in the database
TABLES = {
    "olist_orders_dataset.csv": "orders",
    "olist_order_items_dataset.csv": "order_items",
    "olist_order_payments_dataset.csv": "payments",
    "olist_order_reviews_dataset.csv": "reviews",
    "olist_customers_dataset.csv": "customers",
    "olist_sellers_dataset.csv": "sellers",
    "olist_products_dataset.csv": "products",
    "product_category_name_translation.csv": "category_translation",
    "olist_geolocation_dataset.csv": "geolocation",
}

# Columns that hold dates/times. We store them as text in the standard
# 'YYYY-MM-DD HH:MM:SS' format, which SQLite's date functions understand.
DATE_COLUMNS = {
    "orders": [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],
    "order_items": ["shipping_limit_date"],
    "reviews": ["review_creation_date", "review_answer_timestamp"],
}

# Indexes on the columns we join and filter on most, so queries run fast.
INDEXES = [
    ("orders", "order_id"),
    ("orders", "customer_id"),
    ("orders", "order_purchase_timestamp"),
    ("order_items", "order_id"),
    ("order_items", "seller_id"),
    ("order_items", "product_id"),
    ("payments", "order_id"),
    ("reviews", "order_id"),
    ("customers", "customer_id"),
    ("sellers", "seller_id"),
    ("products", "product_id"),
    ("category_translation", "product_category_name"),
]


def load_csv(path: Path, table: str) -> pd.DataFrame:
    """Read one CSV and clean it up a little before loading."""
    # utf-8-sig removes the hidden 'BOM' character at the start of one file
    df = pd.read_csv(path, encoding="utf-8-sig")
    df.columns = [c.strip() for c in df.columns]

    for col in DATE_COLUMNS.get(table, []):
        df[col] = pd.to_datetime(df[col], errors="coerce").dt.strftime("%Y-%m-%d %H:%M:%S")

    # Fix the dataset's own typos in two column names ("lenght" -> "length")
    df = df.rename(columns=lambda c: c.replace("lenght", "length"))
    return df


def main() -> None:
    if not DATA_DIR.exists():
        sys.exit(f"Can't find the data folder: {DATA_DIR.resolve()}\n"
                 "Put the 9 Olist CSV files in a folder called 'data' next to this script.")

    missing = [f for f in TABLES if not (DATA_DIR / f).exists()]
    if missing:
        sys.exit("These CSV files are missing from the data folder:\n  " + "\n  ".join(missing))

    start = time.time()
    if DB_PATH.exists():
        DB_PATH.unlink()  # start fresh every time so re-running is safe

    with sqlite3.connect(DB_PATH) as conn:
        for csv_name, table in TABLES.items():
            df = load_csv(DATA_DIR / csv_name, table)
            df.to_sql(table, conn, index=False)
            print(f"  loaded {table:<22} {len(df):>9,} rows")

        for table, column in INDEXES:
            conn.execute(f"CREATE INDEX idx_{table}_{column} ON {table}({column})")

        # ---- Sanity checks -------------------------------------------------
        print("\nSanity checks")
        first, last = conn.execute(
            "SELECT MIN(order_purchase_timestamp), MAX(order_purchase_timestamp) FROM orders"
        ).fetchone()
        print(f"  orders placed between {first[:10]} and {last[:10]}")

        orphans = conn.execute(
            """SELECT COUNT(*) FROM order_items oi
               LEFT JOIN sellers s ON s.seller_id = oi.seller_id
               WHERE s.seller_id IS NULL"""
        ).fetchone()[0]
        print(f"  order items with an unknown seller: {orphans}")

        statuses = conn.execute(
            "SELECT order_status, COUNT(*) FROM orders GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
        print("  orders by status: " + ", ".join(f"{s} {n:,}" for s, n in statuses))

    size_mb = DB_PATH.stat().st_size / 1_000_000
    print(f"\nDone in {time.time() - start:.1f}s. Created {DB_PATH} ({size_mb:.0f} MB).")


if __name__ == "__main__":
    main()
