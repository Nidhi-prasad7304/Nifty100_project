import sqlite3
import pandas as pd

from pathlib import Path

from src.analytics.screeners import (
    quality_compounder,
    value_pick,
    growth_accelerator,
    dividend_champion,
    debt_free_blue_chip,
    turnaround_watch,
)

DB_PATH = "data/db/nifty100.db"


def load_financial_ratios():
    conn = sqlite3.connect(DB_PATH)

    query = """
    WITH latest_financial AS (
        SELECT
            fr.*,
            ROW_NUMBER() OVER (
                PARTITION BY fr.company_id
                ORDER BY CAST(substr(fr.year, -4) AS INTEGER) DESC
            ) AS rn
        FROM financial_ratios fr
    )

    SELECT
        fr.*,
        c.company_name,
        pl.sales,
        mc.pe_ratio AS price_to_earnings,
        mc.pb_ratio AS price_to_book,
        mc.dividend_yield_pct

    FROM latest_financial fr

    LEFT JOIN companies c
        ON fr.company_id = c.id

    LEFT JOIN profitandloss pl
        ON fr.company_id = pl.company_id
        AND fr.year = pl.year

    LEFT JOIN market_cap mc
        ON fr.company_id = mc.company_id
        AND CAST(substr(fr.year, -4) AS INTEGER)
            = CAST(substr(mc.year, -4) AS INTEGER)

    WHERE fr.rn = 1
    """

    df = pd.read_sql(query, conn)

    conn.close()
    

    print("Total:", len(df))
    print("P/E < 20:", (df["price_to_earnings"] < 20).sum())
    print("P/B < 3:", (df["price_to_book"] < 3).sum())
    print("D/E < 2:", (df["debt_to_equity"] < 2).sum())
    print("Dividend Yield > 1:", (df["dividend_yield_pct"] > 1).sum())

    print("Final:",
      ((df["price_to_earnings"] < 20) &
       (df["price_to_book"] < 3) &
       (df["debt_to_equity"] < 2) &
       (df["dividend_yield_pct"] > 1)).sum())
    print(df[
    ["price_to_earnings", "price_to_book", "dividend_yield_pct"]
            ].isna().sum())

    return df


def print_results(name, result):
    print("=" * 60)
    print(name)
    print("=" * 60)
    print(f"Companies Found : {len(result)}")

    if len(result) > 0:
        cols = [
            c for c in [
                "company_name",
                "ticker",
                "year",
                "return_on_equity_pct",
                "debt_to_equity",
                "revenue_cagr_5yr",
                "pat_cagr_5yr",
                "free_cash_flow_cr",
            ]
            if c in result.columns
        ]

        print(result[cols].sort_values("company_name"))
    else:
        print("No companies matched.")

    print()


def main():
    df = load_financial_ratios()


    step1 = df[df["price_to_earnings"] < 20]
    step2 = step1[step1["price_to_book"] < 3]
    step3 = step2[step2["debt_to_equity"] < 2]

    print(step3[
    [
        "company_name",
        "price_to_earnings",
        "price_to_book",
        "debt_to_equity",
        "dividend_yield_pct",
    ]
    ].sort_values("price_to_earnings"))

    screeners = {
        "Quality Compounder": quality_compounder(df),
        "Value Pick": value_pick(df),
        "Growth Accelerator": growth_accelerator(df),
        "Dividend Champion": dividend_champion(df),
        "Debt-Free Blue Chip": debt_free_blue_chip(df),
        "Turnaround Watch": turnaround_watch(df),
    }
   
    for name, result in screeners.items():
        print_results(name, result)



if __name__ == "__main__":

    main()