import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "data" / "db" / "nifty100.db"

conn = sqlite3.connect(DB)
cursor = conn.cursor()

# Select 5 random companies
companies = cursor.execute("""
SELECT id, company_name
FROM companies
ORDER BY RANDOM()
LIMIT 5;
""").fetchall()

print("=" * 60)
print("DAY 06 - SPOT CHECK")
print("=" * 60)

tables = [
    "profitandloss",
    "balancesheet",
    "cashflow",
    "market_cap",
    "stock_prices",
    "analysis",
    "documents"
]

for company_id, company_name in companies:
    print(f"\n{company_name} ({company_id})")
    print("-" * 60)

    for table in tables:
        count = cursor.execute(
            f"SELECT COUNT(*) FROM {table} WHERE company_id = ?",
            (company_id,)
        ).fetchone()[0]

        status = "PASS" if count > 0 else "MISSING"

        print(f"{table:<20} {count:>5} rows   {status}")

conn.close()