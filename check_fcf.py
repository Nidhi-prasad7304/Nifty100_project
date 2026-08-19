import sqlite3

DB_PATH = "data/db/nifty100.db"

conn = sqlite3.connect(DB_PATH)

print("=== TABLES ===")

tables = conn.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
      AND name NOT LIKE 'sqlite_%'
""").fetchall()

for table in tables:
    print(table[0])


print("\n=== FCF DATA ===")

rows = conn.execute("""
    SELECT
        company_id,
        year,
        free_cash_flow_cr,
        revenue_cagr_5yr
    FROM financial_ratios
    WHERE free_cash_flow_cr IS NOT NULL
    ORDER BY company_id, year
    LIMIT 20
""").fetchall()

for row in rows:
    print(row)

conn.close()