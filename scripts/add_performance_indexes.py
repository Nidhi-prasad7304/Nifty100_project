import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "db" / "nifty100.db"


INDEXES = [
    (
        "idx_profitandloss_company_year",
        "profitandloss",
        "company_id, year",
    ),
    (
        "idx_balancesheet_company_year",
        "balancesheet",
        "company_id, year",
    ),
    (
        "idx_cashflow_company_year",
        "cashflow",
        "company_id, year",
    ),
    (
        "idx_financial_ratios_company_year",
        "financial_ratios",
        "company_id, year",
    ),
    (
        "idx_sectors_company_id",
        "sectors",
        "company_id",
    ),
]


def main():
    conn = sqlite3.connect(DB_PATH)

    try:
        for index_name, table_name, columns in INDEXES:
            sql = f"""
                CREATE INDEX IF NOT EXISTS {index_name}
                ON {table_name} ({columns})
            """

            conn.execute(sql)
            print(f"Created/verified: {index_name}")

        conn.commit()

        print("\nPerformance indexes applied successfully.")

    finally:
        conn.close()


if __name__ == "__main__":
    main()