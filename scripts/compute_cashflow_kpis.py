import sqlite3
import pandas as pd
import os
import sys
from pathlib import Path

# ============================================================
# PROJECT PATH
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DB_PATH = PROJECT_ROOT / "data" / "db" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"

from src.analytics.cashflow import (
    calculate_fcf,
    calculate_cfo_quality,
    calculate_capex_intensity,
    calculate_fcf_conversion_rate,
    classify_capital_allocation,
)


# ============================================================
# MAIN
# ============================================================

def main():

    # --------------------------------------------------------
    # Database connection
    # --------------------------------------------------------

    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found:\n{DB_PATH}"
        )

    conn = sqlite3.connect(DB_PATH)

    print(f"Connected to: {DB_PATH}")

    # --------------------------------------------------------
    # Load Cash Flow
    #
    # IMPORTANT:
    # Do NOT remove rows having the same company_id + year.
    # They may contain different business data.
    # --------------------------------------------------------

    cashflow = pd.read_sql(
        """
        SELECT
            company_id,
            year,
            operating_activity,
            investing_activity,
            financing_activity
        FROM cashflow
        WHERE company_id IS NOT NULL
          AND year IS NOT NULL
        """,
        conn,
    )

    # --------------------------------------------------------
    # Normalize year
    # --------------------------------------------------------

    cashflow["year_num"] = (
        cashflow["year"]
        .astype(str)
        .str.extract(r"(\d{4})")[0]
    )

    cashflow = cashflow.dropna(subset=["year_num"])

    cashflow["year_num"] = cashflow["year_num"].astype(int)


    # --------------------------------------------------------
    # Aggregate business records by company + year
    #
    # IMPORTANT:
    # This does NOT modify the database.
    #
    # Multiple rows for the same company/year may contain   
    # different business data. For capital allocation we need
    # ONE annual company-level cash-flow position.
    #
    # Therefore the cash-flow components are summed.
    # --------------------------------------------------------

    cashflow = (
        cashflow
        .groupby(
            ["company_id", "year_num"],
            as_index=False
        )
        .agg(
            operating_activity=("operating_activity", "sum"),
            investing_activity=("investing_activity", "sum"),
            financing_activity=("financing_activity", "sum"),
        )
    )


    # --------------------------------------------------------
    # Source validation
    # --------------------------------------------------------

    print("\nCash-flow source:")
    print(f"Rows     : {len(cashflow)}")
    print(f"Companies: {cashflow['company_id'].nunique()}")

    if not cashflow.empty:
        print(
            f"Years    : "
            f"{cashflow['year_num'].min()} - "
            f"{cashflow['year_num'].max()}"
        )

    # --------------------------------------------------------
    # Load P&L separately
    #
    # We DO NOT merge the full P&L table with cashflow.
    # A company/year can have multiple business records.
    # --------------------------------------------------------

    pnl = pd.read_sql(
        """
        SELECT
            company_id,
            year,
            sales,
            operating_profit,
            net_profit
        FROM profitandloss
        WHERE company_id IS NOT NULL
          AND year IS NOT NULL
        """,
        conn,
    )

    pnl["year_num"] = (
        pnl["year"]
        .astype(str)
        .str.extract(r"(\d{4})")[0]
    )

    pnl = pnl.dropna(subset=["year_num"])

    pnl["year_num"] = pnl["year_num"].astype(int)

    # --------------------------------------------------------
    # Create P&L lookup
    #
    # IMPORTANT:
    # We don't alter the database.
    #
    # If multiple business records exist for the same
    # company/year, calculate P&L-based metrics from the
    # available rows without creating a cartesian merge.
    # --------------------------------------------------------

    pnl_lookup = (
        pnl.groupby(
            ["company_id", "year_num"],
            as_index=False
        )
        .agg(
            sales=("sales", "sum"),
            operating_profit=("operating_profit", "sum"),
            net_profit=("net_profit", "sum"),
        )
    )

    # --------------------------------------------------------
    # Calculate CFO quality using company history
    # --------------------------------------------------------

    cfo_quality_map = {}

    for company_id, company_pnl in pnl.groupby("company_id"):

        company_pnl = (
            company_pnl
            .sort_values("year_num")
        )

        # If multiple business records exist in one year,
        # aggregate only for calculation purposes.
        annual_pnl = (
            company_pnl
            .groupby("year_num", as_index=False)
            .agg(
                net_profit=("net_profit", "sum")
            )
        )

        company_cashflow = (
            cashflow[
                cashflow["company_id"] == company_id
            ]
            .groupby("year_num", as_index=False)
            .agg(
                operating_activity=(
                    "operating_activity",
                    "sum"
                )
            )
        )

        history = annual_pnl.merge(
            company_cashflow,
            on="year_num",
            how="inner"
        ).sort_values("year_num")

        if len(history) >= 5:

            cfo_score, quality = calculate_cfo_quality(
                history["operating_activity"].tolist(),
                history["net_profit"].tolist(),
            )

        else:
            cfo_score, quality = None, None

        cfo_quality_map[company_id] = (
            cfo_score,
            quality
        )

    # --------------------------------------------------------
    # Calculate Cash Flow KPIs
    # --------------------------------------------------------

    results = []
    patterns = []

    for _, row in cashflow.iterrows():

        company_id = row["company_id"]
        year = int(row["year_num"])

        # ----------------------------------------------------
        # Get P&L values for this company/year
        # ----------------------------------------------------

        pnl_match = pnl_lookup[
            (pnl_lookup["company_id"] == company_id)
            &
            (pnl_lookup["year_num"] == year)
        ]

        if not pnl_match.empty:

            pnl_row = pnl_match.iloc[0]

            sales = pnl_row["sales"]
            operating_profit = pnl_row["operating_profit"]

        else:

            sales = None
            operating_profit = None

        # ----------------------------------------------------
        # CFO quality
        # ----------------------------------------------------

        cfo_score, quality = cfo_quality_map.get(
            company_id,
            (None, None)
        )

        # ----------------------------------------------------
        # FCF
        # ----------------------------------------------------

        fcf = calculate_fcf(
            row["operating_activity"],
            row["investing_activity"],
        )

        # ----------------------------------------------------
        # CapEx intensity
        # ----------------------------------------------------

        capex, capex_label = calculate_capex_intensity(
            row["investing_activity"],
            sales,
        )

        # ----------------------------------------------------
        # FCF conversion
        # ----------------------------------------------------

        conversion = calculate_fcf_conversion_rate(
            row["operating_activity"],
            row["investing_activity"],
            operating_profit,
        )

        # ----------------------------------------------------
        # Capital allocation pattern
        #
        # IMPORTANT:
        # Pattern is calculated directly from the cash-flow row.
        # No company/year deduplication.
        # No database modification.
        # ----------------------------------------------------

        (
            cfo_sign,
            cfi_sign,
            cff_sign,
            pattern,
        ) = classify_capital_allocation(
            row["operating_activity"],
            row["investing_activity"],
            row["financing_activity"],
            quality,
        )

        # ----------------------------------------------------
        # KPI result
        # ----------------------------------------------------

        results.append(
            {
                "company_id": company_id,
                "year": year,
                "fcf": fcf,
                "cfo_quality_score": cfo_score,
                "cfo_quality_label": quality,
                "capex_intensity": capex,
                "capex_label": capex_label,
                "fcf_conversion_rate": conversion,
            }
        )

        # ----------------------------------------------------
        # Capital allocation result
        # ----------------------------------------------------

        patterns.append(
            {
                "company_id": company_id,
                "year": year,
                "cfo_sign": cfo_sign,
                "cfi_sign": cfi_sign,
                "cff_sign": cff_sign,
                "pattern_label": pattern,
            }
        )

    # ========================================================
    # Save KPI table
    # ========================================================

    kpi_df = pd.DataFrame(results)

    kpi_df.to_sql(
        "cashflow_kpis",
        conn,
        if_exists="replace",
        index=False,
    )

    # ========================================================
    # Save capital allocation
    # ========================================================

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    capital_df = pd.DataFrame(patterns)

    capital_file = OUTPUT_DIR / "capital_allocation.csv"

    capital_df.to_csv(
        capital_file,
        index=False,
    )

    # ========================================================
    # Validation / reporting
    # ========================================================

    print("\nCash-flow KPI output:")
    print(f"Rows      : {len(kpi_df)}")
    print(
        f"Companies : "
        f"{kpi_df['company_id'].nunique()}"
    )

    print("\nCapital allocation output:")
    print(f"Rows      : {len(capital_df)}")
    print(
        f"Companies : "
        f"{capital_df['company_id'].nunique()}"
    )

    if not capital_df.empty:
        print(
            f"Years     : "
            f"{capital_df['year'].min()} - "
            f"{capital_df['year'].max()}"
        )

    print("\nPattern distribution:")
    print(
        capital_df["pattern_label"]
        .value_counts()
        .sort_index()
        .to_string()
    )

    print(
        f"\n✅ Cash Flow KPIs calculated successfully."
    )

    print(
        f"✅ Capital allocation saved to:\n"
        f"{capital_file}"
    )

    print(
        "\n⚠️ Database source data was not modified."
    )

    conn.close()


if __name__ == "__main__":
    main()