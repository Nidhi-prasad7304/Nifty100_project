import sqlite3
import pandas as pd
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "db" / "nifty100.db"

OUTPUT = BASE_DIR / "output" / "roe_edge_cases.log"


conn = sqlite3.connect(DB_PATH)


# Load financial ratios (computed ROE)
ratios = pd.read_sql(
    """
    SELECT
        company_id,
        year,
        return_on_equity_pct
    FROM financial_ratios
    """,
    conn
)


# Load source company ROE
companies = pd.read_sql(
    """
    SELECT
        id AS company_id,
        roe_percentage
    FROM companies
    """,
    conn
)


# Merge
df = ratios.merge(
    companies,
    on="company_id",
    how="left"
)


# Calculate difference

df["roe_difference"] = abs(
    df["return_on_equity_pct"]
    -
    df["roe_percentage"]
)


# Create log

OUTPUT.parent.mkdir(exist_ok=True)


with open(OUTPUT, "w") as f:

    f.write(
        "========== ROE EDGE CASE REPORT ==========\n\n"
    )


    for _, row in df.iterrows():

        if (
            pd.notna(row["roe_percentage"])
            and row["roe_difference"] > 5
        ):

            f.write(
f"""
Company: {row['company_id']}
Year: {row['year']}

Computed ROE (Analytics):
{row['return_on_equity_pct']:.2f}%

Source ROE (Display Only):
{row['roe_percentage']:.2f}%

Difference:
{row['roe_difference']:.2f}%

Status:
Review Source Anomaly

-----------------------------

"""
            )


conn.close()

print("✅ ROE edge case report generated")
print(f"File: {OUTPUT}")