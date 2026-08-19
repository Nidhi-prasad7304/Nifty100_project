import sqlite3
from pathlib import Path
from datetime import datetime
import pandas as pd
import traceback

# Audit records
audit_records = []

def log_audit(file_name, table_name, rows_loaded, status):
    audit_records.append({
        "file_name": file_name,
        "table_name": table_name,
        "rows_loaded": rows_loaded,
        "load_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": status
    })

from .loader import load_processed_excels

BASE = Path(__file__).resolve().parent.parent

AUDIT = BASE / "data" / "audit"
AUDIT.mkdir(parents=True, exist_ok=True)
DB = BASE / "data" / "db" / "nifty100.db"
SCHEMA = BASE / "sql" / "schema.sql"

# Delete old database
if DB.exists():
    DB.unlink()

DB.parent.mkdir(parents=True, exist_ok=True)

print("DB Path:", DB.resolve())
print("Schema Path:", SCHEMA.resolve())

conn = sqlite3.connect(DB)
conn.execute("PRAGMA foreign_keys = ON")

with open(SCHEMA, "r", encoding="utf-8") as f:
    conn.executescript(f.read())

datasets = load_processed_excels()


# ----------------------------------------------------
# Clean company_id columns
# ----------------------------------------------------
for table, df in datasets.items():
    if "company_id" in df.columns:
        df["company_id"] = (
            df["company_id"]
            .astype(str)
            .str.strip()
            .str.upper()
        )

datasets["companies"]["id"] = (
    datasets["companies"]["id"]
    .astype(str)
    .str.strip()
    .str.upper()
)
        

# ----------------------------------------------------
# Load only the required 10 tables
# ----------------------------------------------------
load_order = [
    "companies",
    "profitandloss",
    "balancesheet",
    "cashflow",
    "analysis",
    "documents",
    "sectors",
    "market_cap",
    "stock_prices",
    "financial_ratios"
]

for table in load_order:

    print(f"\nLoading {table}...")





    # -----------------------------
    # INSERT TABLE
    # -----------------------------
    try:
        datasets[table].to_sql(
            table,
            conn,
            if_exists="append",
            index=False
        )

        rows_loaded = len(datasets[table])

        log_audit(
            file_name=f"{table}.xlsx",
            table_name=table,
            rows_loaded=rows_loaded,
            status="SUCCESS"
        )

        print(f"✓ {table} loaded ({rows_loaded} rows)")

    except Exception as e:

        traceback.print_exc()

        log_audit(
            file_name=f"{table}.xlsx",
            table_name=table,
            rows_loaded=0,
            status=f"FAILED: {repr(e)}"
        )

        print(f"\nERROR loading {table}")
        print(type(e).__name__)
        print(repr(e))


audit_df = pd.DataFrame(audit_records)

audit_file = AUDIT / "load_audit.csv"  

audit_df.to_csv(audit_file, index=False)

print(f"\nAudit saved to: {audit_file}")

cursor = conn.execute("PRAGMA foreign_key_check;")
errors = cursor.fetchall()

if errors:
    print("Foreign Key Errors:")
    for error in errors:
        print(error)
else:
    print("✅ No Foreign Key Violations")

cursor = conn.execute("PRAGMA integrity_check;")
print("Integrity Check:", cursor.fetchone()[0])
conn.commit()

print("\nDatabase created successfully.")

print("\nDatabase Row Counts:")

cursor = conn.cursor()

for table in load_order:
    result = cursor.execute(
        f"SELECT COUNT(*) FROM {table}"
    ).fetchone()

    print(
        f"{table}: {result[0]}"
    )

conn.execute("ANALYZE")

conn.close()