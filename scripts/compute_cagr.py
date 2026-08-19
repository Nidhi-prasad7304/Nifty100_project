import sqlite3
import pandas as pd

import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, PROJECT_ROOT)



from src.analytics.cagr import (
    compute_revenue_cagr,
    compute_pat_cagr,
    compute_eps_cagr,
)

DB_PATH = "data/db/nifty100.db"


def main():
    conn = sqlite3.connect(DB_PATH)

    # Read financial statements
    pnl = pd.read_sql(
    """
    SELECT
        company_id,
        year,
        sales,
        net_profit,
        eps
    FROM profitandloss
    ORDER BY company_id, year
    """,
    conn,
)

    results = []

    for company_id in pnl["company_id"].unique():

        company = pnl[pnl["company_id"] == company_id].copy()
       

        # Extract the 4-digit year (e.g. "Mar 2024" -> 2024)
        company["year"] = company["year"].astype(str).str.extract(r"(\d{4})")

        # Remove rows like "TTM" that don't contain a year
        company = company.dropna(subset=["year"])

        # Convert extracted year to integer
        company["year"] = company["year"].astype(int)

        company = company.sort_values("year")

        company = company.sort_values("year")   
        

        

        revenue_history = dict(zip(company["year"], company["sales"]))
        pat_history = dict(zip(company["year"], company["net_profit"]))
        eps_history = dict(zip(company["year"], company["eps"]))

        metrics = {"company_id": company_id}


        metrics.update(compute_revenue_cagr(revenue_history))
        metrics.update(compute_pat_cagr(pat_history))
        metrics.update(compute_eps_cagr(eps_history))

        results.append(metrics)

    growth_df = pd.DataFrame(results)

    # Save results
    growth_df.to_sql(
        "growth_metrics",
        conn,
        if_exists="replace",
        index=False,
    )

    conn.close()

    print("✅ CAGR metrics calculated successfully.")


if __name__ == "__main__":
    main()