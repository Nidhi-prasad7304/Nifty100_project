import sqlite3

DB_PATH = "data/db/nifty100.db"

conn = sqlite3.connect(DB_PATH)

print("TABLES:")
tables = conn.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
    ORDER BY name
""").fetchall()

for row in tables:
    print(row[0])

print("\nCOLUMNS:")

for row in tables:
    table = row[0]

    print(f"\n{table}")

    columns = conn.execute(
        f"PRAGMA table_info({table})"
    ).fetchall()

    for column in columns:
        print(f"  - {column[1]}")

conn.close()
