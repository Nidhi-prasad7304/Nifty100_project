"""Generate the Day 45 validation failure report."""

from pathlib import Path
import sqlite3
import pandas as pd


DB_PATH = Path("data/db/nifty100.db")
OUTPUT_PATH = Path("output/validation_failures.csv")


def generate_validation_report() -> pd.DataFrame:
    """Generate validation issues found in the project database."""

    conn = sqlite3.connect(DB_PATH)

    failures = []

    companies = pd.read_sql_query(
        "SELECT id AS company_id FROM companies",
        conn,
    )

    master_ids = set(
        companies["company_id"]
        .dropna()
        .astype(str)
        .str.strip()
        .str.upper()
    )

    # ---------------------------------------------------------
    # Check company-level records for missing/unknown IDs.
    # ---------------------------------------------------------
    tables = [
        "profitandloss",
        "balancesheet",
        "cashflow",
        "financial_ratios",
        "market_cap",
        "stock_prices",
        "cashflow_kpis",
    ]

    for table in tables:
        try:
            df = pd.read_sql_query(
                f"SELECT * FROM {table}",
                conn,
            )
        except Exception:
            continue

        if "company_id" not in df.columns:
            continue

        for company_id in df["company_id"].dropna().astype(str):
            normalized = company_id.strip().upper()

            if normalized not in master_ids:
                failures.append(
                    {
                        "company_id": normalized,
                        "field": "company_id",
                        "issue": f"Unknown company ID in {table}",
                        "severity": "ERROR",
                    }
                )

        missing_count = int(df["company_id"].isna().sum())

        if missing_count:
            failures.append(
                {
                    "company_id": "",
                    "field": "company_id",
                    "issue": (
                        f"{missing_count} NULL company_id values "
                        f"in {table}"
                    ),
                    "severity": "ERROR",
                }
            )

    conn.close()

    columns = [
        "company_id",
        "field",
        "issue",
        "severity",
    ]

    result = pd.DataFrame(failures, columns=columns)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT_PATH, index=False)

    return result


if __name__ == "__main__":
    df = generate_validation_report()

    print("=" * 80)
    print("DAY 45 — VALIDATION FAILURE REPORT")
    print("=" * 80)
    print(f"Output: {OUTPUT_PATH}")
    print(f"Failures: {len(df)}")

    if df.empty:
        print("No validation failures detected.")
    else:
        print(df.to_string(index=False))
