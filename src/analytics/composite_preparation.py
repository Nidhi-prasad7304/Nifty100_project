"""
Composite Score Preparation
============================

Day 17 - Composite Score & Export

This module prepares the financial data required by the
composite quality score engine.

Day 17 required inputs:

    Profitability
        - ROE
        - ROCE
        - NPM

    Cash Quality
        - FCF CAGR
        - CFO/PAT ratio
        - FCF positive flag

    Growth
        - Revenue CAGR
        - PAT CAGR

    Leverage
        - Debt-to-Equity
        - Interest Coverage Ratio

This module:

    1. Loads financial_ratios from SQLite.
    2. Loads net_profit from profitandloss.
    3. Calculates CFO/PAT ratio.
    4. Calculates FCF positive flag.
    5. Calculates 5-year FCF CAGR.
    6. Validates the required Day 17 columns.
    7. Returns a prepared DataFrame.

IMPORTANT
---------
- No source rows are deleted.
- No source rows are deduplicated.
- No SQLite tables are modified.
- The composite score is NOT calculated here.
- P10/P90 normalization is NOT performed here.

Those operations belong to the composite score engine.
"""

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

# ============================================================
# PROJECT / DATABASE PATH
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "data" / "db" / "nifty100.db"


# ============================================================
# REQUIRED DAY 17 COLUMNS
# ============================================================

REQUIRED_RATIO_COLUMNS = [
    "company_id",
    "year",
    # Profitability
    "return_on_equity_pct",
    "return_on_capital_employed_pct",
    "net_profit_margin_pct",
    # Cash flow
    "free_cash_flow_cr",
    "cash_from_operations_cr",
    # Growth
    "revenue_cagr_5yr",
    "pat_cagr_5yr",
    # Leverage
    "debt_to_equity",
    "interest_coverage",
    # Sector
    "broad_sector",
]


# ============================================================
# LOAD DATA
# ============================================================


def load_composite_data(
    db_path: str | Path = DB_PATH,
) -> pd.DataFrame:
    """
    Load the data required for Day 17.

    financial_ratios supplies most KPI columns.

    profitandloss supplies net_profit, which is required
    for calculating CFO/PAT.

    No source rows are deleted or deduplicated.
    """

    db_path = Path(db_path)

    if not db_path.exists():
        raise FileNotFoundError(f"Database not found: {db_path}")

    conn = sqlite3.connect(db_path)

    try:
        ratios = pd.read_sql_query(
            """
            SELECT *
            FROM financial_ratios
            """,
            conn,
        )

        profit_loss = pd.read_sql_query(
            """
            SELECT
                company_id,
                year,
                net_profit
            FROM profitandloss
            """,
            conn,
        )

    finally:
        conn.close()

    print("\n========== COMPOSITE DATA LOAD ==========")

    print(f"financial_ratios rows : {len(ratios)}")

    print(f"profitandloss rows    : {len(profit_loss)}")

    # --------------------------------------------------------
    # Merge net profit into the composite input.
    #
    # IMPORTANT:
    # We do not deduplicate either source table.
    # --------------------------------------------------------

    df = ratios.merge(
        profit_loss,
        on=["company_id", "year"],
        how="left",
        suffixes=("", "_pl"),
    )

    print(f"Prepared rows         : {len(df)}")

    return df


# ============================================================
# CFO / PAT RATIO
# ============================================================


def calculate_cfo_pat_ratio(
    cfo: pd.Series,
    pat: pd.Series,
) -> pd.Series:
    """
    Calculate CFO/PAT ratio.

    Formula:

        CFO/PAT =
            Cash From Operations / Net Profit

    Invalid cases return NaN:

        - CFO is missing
        - PAT is missing
        - PAT is zero
    """

    cfo = pd.to_numeric(
        cfo,
        errors="coerce",
    )

    pat = pd.to_numeric(
        pat,
        errors="coerce",
    )

    result = pd.Series(
        np.nan,
        index=cfo.index,
        dtype=float,
    )

    valid = cfo.notna() & pat.notna() & (pat != 0)

    result.loc[valid] = cfo.loc[valid] / pat.loc[valid]

    return result


# ============================================================
# FCF POSITIVE FLAG
# ============================================================


def calculate_fcf_positive_flag(
    fcf: pd.Series,
) -> pd.Series:
    """
    Calculate the FCF positive flag.

    Rules:

        FCF > 0   -> 1
        FCF <= 0  -> 0
        FCF NULL  -> NaN
    """

    fcf = pd.to_numeric(
        fcf,
        errors="coerce",
    )

    return fcf.gt(0).astype(float).where(fcf.notna())


# ============================================================
# YEAR EXTRACTION
# ============================================================


def extract_year(
    series: pd.Series,
) -> pd.Series:
    """
    Extract a four-digit year from a year column.

    Examples:

        'Mar 2020' -> 2020
        'FY2021'   -> 2021
        '2022'     -> 2022
    """

    return (
        series.astype(str)
        .str.extract(
            r"(\d{4})",
            expand=False,
        )
        .astype(float)
    )


# ============================================================
# FCF CAGR
# ============================================================


def calculate_fcf_cagr(
    df: pd.DataFrame,
    years: int = 5,
) -> pd.Series:
    """
    Calculate 5-year FCF CAGR.

    Formula:

        CAGR =
            ((Ending FCF / Beginning FCF)
             ** (1 / years) - 1) * 100

    CAGR is calculated only when:

        - a matching prior-year observation exists
        - beginning FCF exists
        - ending FCF exists
        - beginning FCF > 0
        - ending FCF >= 0

    If the beginning FCF is zero or negative,
    conventional CAGR is not meaningful and NaN is returned.

    No rows are removed.
    """

    result = pd.Series(
        np.nan,
        index=df.index,
        dtype=float,
    )

    working = df.copy()

    working["_year_num"] = extract_year(working["year"])

    working = working.sort_values(
        [
            "company_id",
            "_year_num",
        ]
    )

    for company_id, group in working.groupby(
        "company_id",
        sort=False,
    ):
        group = group.sort_values("_year_num")

        for current_idx in group.index:
            current_year = group.loc[
                current_idx,
                "_year_num",
            ]

            if pd.isna(current_year):
                continue

            target_year = current_year - years

            candidates = group[group["_year_num"] == target_year]

            if candidates.empty:
                continue

            # We do not delete the additional records.
            # If multiple observations exist for the same
            # target year, use the last available observation
            # only for this CAGR calculation.
            start_idx = candidates.index[-1]

            start_fcf = pd.to_numeric(
                group.loc[
                    start_idx,
                    "free_cash_flow_cr",
                ],
                errors="coerce",
            )

            end_fcf = pd.to_numeric(
                group.loc[
                    current_idx,
                    "free_cash_flow_cr",
                ],
                errors="coerce",
            )

            if pd.isna(start_fcf):
                continue

            if pd.isna(end_fcf):
                continue

            if start_fcf <= 0:
                continue

            if end_fcf < 0:
                continue

            result.loc[current_idx] = ((end_fcf / start_fcf) ** (1 / years) - 1) * 100

    return result


# ============================================================
# VALIDATE INPUT DATA
# ============================================================


def validate_composite_input(
    df: pd.DataFrame,
) -> None:
    """
    Validate that all Day 17 source columns exist.
    """

    missing = [column for column in REQUIRED_RATIO_COLUMNS if column not in df.columns]

    if missing:
        raise ValueError(
            "Missing required Day 17 columns:\n"
            + "\n".join(f"  - {column}" for column in missing)
        )

    if "net_profit" not in df.columns:
        raise ValueError("Missing required column: net_profit")

    print("\n========== INPUT VALIDATION ==========")

    print("All required Day 17 columns are present.")


# ============================================================
# PREPARE COMPOSITE INPUT
# ============================================================


def prepare_composite_data(
    db_path: str | Path = DB_PATH,
) -> pd.DataFrame:
    """
    Prepare all derived metrics required by the
    Day 17 composite score engine.

    Returns:
        pandas.DataFrame
    """

    df = load_composite_data(db_path)

    validate_composite_input(df)

    # --------------------------------------------------------
    # CFO / PAT
    # --------------------------------------------------------

    df["cfo_pat_ratio"] = calculate_cfo_pat_ratio(
        df["cash_from_operations_cr"],
        df["net_profit"],
    )

    # --------------------------------------------------------
    # FCF positive flag
    # --------------------------------------------------------

    df["fcf_positive_flag"] = calculate_fcf_positive_flag(df["free_cash_flow_cr"])

    # --------------------------------------------------------
    # FCF CAGR
    # --------------------------------------------------------

    df["fcf_cagr"] = calculate_fcf_cagr(
        df,
        years=5,
    )

    return df


# ============================================================
# SUMMARY
# ============================================================


def print_composite_summary(
    df: pd.DataFrame,
) -> None:
    """
    Print a validation summary of the prepared Day 17 data.
    """

    print("\n========== COMPOSITE PREPARATION SUMMARY ==========")

    print(f"Total rows        : {len(df)}")

    if "company_id" in df.columns:
        print(f"Unique companies  : {df['company_id'].nunique()}")

    print("\nDerived metric availability:")

    derived_columns = [
        "fcf_cagr",
        "cfo_pat_ratio",
        "fcf_positive_flag",
    ]

    for column in derived_columns:
        available = df[column].notna().sum()

        missing = df[column].isna().sum()

        print(f"{column:25s} available={available:<6} missing={missing}")

    print("\n========== DAY 17 SAMPLE ==========")

    sample_columns = [
        "company_id",
        "year",
        "broad_sector",
        "return_on_equity_pct",
        "return_on_capital_employed_pct",
        "net_profit_margin_pct",
        "free_cash_flow_cr",
        "cash_from_operations_cr",
        "net_profit",
        "fcf_cagr",
        "cfo_pat_ratio",
        "fcf_positive_flag",
        "revenue_cagr_5yr",
        "pat_cagr_5yr",
        "debt_to_equity",
        "interest_coverage",
    ]

    available_columns = [column for column in sample_columns if column in df.columns]

    print(df[available_columns].head(20).to_string(index=False))


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    print("Starting Day 17 composite preparation...")

    print(f"Database: {DB_PATH}")

    composite_df = prepare_composite_data(DB_PATH)

    print_composite_summary(composite_df)
