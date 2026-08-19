import sqlite3
import pandas as pd
from pathlib import Path
import os
import numpy as np

os.makedirs("output", exist_ok=True)

log_file = Path("output/ratio_edge_cases.log")

# -----------------------------
# Database Connection
# -----------------------------
BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "db" / "nifty100.db"

conn = sqlite3.connect(DB_PATH)

print(f"Connected to: {DB_PATH}")


# -----------------------------
# Load Tables
# -----------------------------
companies = pd.read_sql("SELECT * FROM companies", conn)
profitandloss = pd.read_sql("SELECT * FROM profitandloss", conn)

balancesheet = pd.read_sql("SELECT * FROM balancesheet", conn)
cashflow = pd.read_sql("SELECT * FROM cashflow", conn)
sectors = pd.read_sql("SELECT * FROM sectors", conn)

print("\nLoaded Tables:")
print(f"Companies      : {len(companies)}")
print(f"Profit & Loss  : {len(profitandloss)}")
print(f"Balance Sheet  : {len(balancesheet)}")
print(f"Cash Flow      : {len(cashflow)}")


# Merge Profit & Loss with Balance Sheet
financial = profitandloss.merge(
    balancesheet,
    on=["company_id", "year"],
    how="inner",
    suffixes=("_pl", "_bs")
)

# Merge with Cash Flow
financial = financial.merge(
    cashflow,
    on=["company_id", "year"],
    how="left"
)

financial = financial.merge(
    sectors[["company_id", "broad_sector"]],
    on="company_id",
    how="left"
)

financial = financial.merge(
    companies[
        [
            "id",
            "roce_percentage"
        ]
    ],
    left_on="company_id",
    right_on="id",
    how="left"
)


# -----------------------------
# Shareholders' Equity
# -----------------------------
financial["shareholders_equity"] = (
    financial["equity_capital"].fillna(0)
    + financial["reserves"].fillna(0)
)


# -----------------------------
# Net Profit Margin
# -----------------------------
financial["net_profit_margin_pct"] = np.where(
    financial["sales"] != 0,
    financial["net_profit"] / financial["sales"] * 100,
    np.nan
)


# -----------------------------
# Operating Profit Margin
# -----------------------------
financial["operating_profit_margin_pct"] = np.where(
    financial["sales"] != 0,
    financial["operating_profit"] / financial["sales"] * 100,
    np.nan
)


# -----------------------------
# Return on Equity
# -----------------------------
financial["return_on_equity_pct"] = np.where(
    financial["shareholders_equity"] != 0,
    financial["net_profit"] /
    financial["shareholders_equity"] * 100,
    np.nan
)


# -----------------------------
# Return on Assets
# -----------------------------
financial["return_on_assets_pct"] = np.where(
    financial["total_assets"] != 0,
    financial["net_profit"] / financial["total_assets"] * 100,
    np.nan
)


# -----------------------------
# Return on Capital Employed (ROCE)
# -----------------------------
financial["return_on_capital_employed_pct"] = np.where(
    (
        financial["shareholders_equity"] +
        financial["borrowings"]
    ) != 0,

    financial["operating_profit"] /
    (
        financial["shareholders_equity"] +
        financial["borrowings"]
    ) * 100,

    np.nan
)


# -----------------------------
# Debt to Equity
# -----------------------------
financial["debt_to_equity"] = np.where(
    financial["shareholders_equity"] != 0,
    financial["borrowings"] /
    financial["shareholders_equity"],
    np.nan
)

financial["de_warning"] = np.where(
    (financial["broad_sector"].str.lower() != "financials") &
    (financial["debt_to_equity"] > 2),
    "High Debt",
    None
)


# -----------------------------
# Interest Coverage Ratio
# ICR = (Operating Profit + Other Income) / Interest
# -----------------------------
financial["interest_coverage"] = np.where(
    financial["interest"] != 0,
    (
        financial["operating_profit"].fillna(0)
        + financial["other_income"].fillna(0)
    ) / financial["interest"],
    np.nan
)


# -----------------------------
# Debt Free Label
# -----------------------------
financial["icr_label"] = np.where(
    financial["interest"] == 0,
    "Debt Free",
    ""
)


# -----------------------------
# ICR Warning
# -----------------------------
financial["icr_warning_flag"] = np.where(
    financial["interest_coverage"].notna()
    & (financial["interest_coverage"] < 1.5),
    True,
    False
)


# -----------------------------
# Asset Turnover
# -----------------------------
financial["asset_turnover"] = np.where(
    financial["total_assets"] != 0,
    financial["sales"] /
    financial["total_assets"],
    np.nan
)


# -----------------------------
# Cash Flow Metrics
# -----------------------------
financial["cash_from_operations_cr"] = financial["operating_activity"]

financial["capex_cr"] = -financial["investing_activity"]

financial["free_cash_flow_cr"] = (
    financial["operating_activity"] +
    financial["investing_activity"]
)


# -----------------------------
# EPS
# -----------------------------
financial["earnings_per_share"] = financial["eps"]


# -----------------------------
# Book Value Per Share
# -----------------------------
financial["book_value_per_share"] = np.where(
    financial["equity_capital"] != 0,
    financial["shareholders_equity"] /
    financial["equity_capital"],
    np.nan
)


# -----------------------------
# Dividend Payout
# -----------------------------
financial["dividend_payout_ratio_pct"] = financial["dividend_payout"]


# -----------------------------
# Total Debt
# -----------------------------
financial["total_debt_cr"] = financial["borrowings"]

financial["previous_debt_cr"] = (
    financial
    .groupby("company_id")["total_debt_cr"]
    .shift(1)
)

financial["debt_declining"] = (
    financial["previous_debt_cr"].notna()
    & financial["total_debt_cr"].notna()
    & (
        financial["total_debt_cr"]
        < financial["previous_debt_cr"]
    )
)


# -----------------------------
# Calculated KPI Sample
# -----------------------------
print("\nCalculated KPI Sample:")

print(
    financial[
        [
            "company_id",
            "year",
            "net_profit_margin_pct",
            "operating_profit_margin_pct",
            "return_on_equity_pct",
            "debt_to_equity",
            "interest_coverage",
            "asset_turnover",
            "free_cash_flow_cr"
        ]
    ].head(10)
)


# -----------------------------
# Extract Year
# -----------------------------
import re


def extract_year(value):
    match = re.search(r"\d{4}", str(value))
    return int(match.group()) if match else None


financial["year_num"] = financial["year"].apply(extract_year)

financial = financial.sort_values(
    ["company_id", "year_num"]
)


# -----------------------------
# CAGR
# -----------------------------
from src.analytics.cagr import calculate_cagr


def populate_cagr(df, source_column, target_column, years):
    """Populate CAGR using exact calendar-year windows."""

    for _, grp in df.groupby("company_id"):

        grp = grp.sort_values("year_num")

        for idx, row in grp.iterrows():

            end_year = row["year_num"]
            start_year = end_year - years

            start_rows = grp[
                grp["year_num"] == start_year
            ]

            if start_rows.empty:
                continue

            start = start_rows.iloc[0][source_column]
            end = row[source_column]

            cagr, flag = calculate_cagr(
                start,
                end,
                years
            )

            df.loc[idx, target_column] = cagr


populate_cagr(
    financial,
    "sales",
    "revenue_cagr_3yr",
    3
)

populate_cagr(
    financial,
    "sales",
    "revenue_cagr_5yr",
    5
)

populate_cagr(
    financial,
    "net_profit",
    "pat_cagr_5yr",
    5
)

populate_cagr(
    financial,
    "eps",
    "eps_cagr_5yr",
    5
)


# -----------------------------
# Composite Quality Score
# -----------------------------
from src.analytics.quality_score import calculate_quality_score

financial["composite_quality_score"] = financial.apply(
    calculate_quality_score,
    axis=1
)


# -----------------------------
# ROCE Edge Case Log
# -----------------------------
with open(log_file, "w") as f:

    f.write("========== ROCE EDGE CASES ==========\n\n")

    for _, row in financial.iterrows():

        if (
            pd.notna(row["roce_percentage"])
            and pd.notna(row["return_on_capital_employed_pct"])
        ):

            computed = row["return_on_capital_employed_pct"]
            source = row["roce_percentage"]
            diff = abs(computed - source)

            if diff > 5:

                # Categorize anomaly
                if row["broad_sector"] == "Financials":
                    category = "Sector-Specific Difference"

                elif computed > 100:
                    category = "Formula Discrepancy"

                else:
                    category = "Data Source Issue"

                f.write(
                    f"""
Company: {row['company_id']}
Year: {row['year']}
Computed ROCE: {computed:.2f}
Source ROCE: {source:.2f}
Difference: {diff:.2f}

Category: {category}

-----------------------------
"""
                )


# -----------------------------
# Placeholder for Results
# -----------------------------
records = []


# -----------------------------
# Financial Ratios Output
# -----------------------------
ratio_df = financial[
    [
        "company_id",
        "year",
        "net_profit_margin_pct",
        "operating_profit_margin_pct",
        "return_on_equity_pct",
        "debt_to_equity",
        "broad_sector",
        "de_warning",
        "interest_coverage",
        "asset_turnover",
        "free_cash_flow_cr",
        "capex_cr",
        "earnings_per_share",
        "book_value_per_share",
        "dividend_payout_ratio_pct",
        "total_debt_cr",
        "cash_from_operations_cr",
        "revenue_cagr_3yr",
        "revenue_cagr_5yr",
        "pat_cagr_5yr",
        "eps_cagr_5yr",
        "debt_declining",
        "return_on_capital_employed_pct",
        "return_on_assets_pct",
        "roce_percentage",
        "composite_quality_score"
    ]
]


ratio_df.to_sql(
    "financial_ratios",
    conn,
    if_exists="replace",
    index=False
)


count = pd.read_sql(
    "SELECT COUNT(*) AS total_rows FROM financial_ratios",
    conn
)

print(count)

print("\nReady to calculate financial ratios...")

conn.close()