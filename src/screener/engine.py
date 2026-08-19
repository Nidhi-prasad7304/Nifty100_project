import sqlite3

import pandas as pd
import yaml


def load_config(path):
    with open(path, "r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def load_financial_ratios(db_path):
    conn = sqlite3.connect(db_path)

    df = pd.read_sql_query("SELECT * FROM financial_ratios", conn)

    conn.close()

    # Extract numeric year
    df["year_num"] = df["year"].str.extract(r"(\d{4})").astype(int)

    # Keep latest row for each company
    df = (
        df.sort_values("year_num")
        .groupby("company_id", as_index=False)
        .tail(1)
        .drop(columns="year_num")
    )

    return df


def apply_filters(df, filters):
    """
    Apply screener threshold filters to financial ratios DataFrame.
    """
    # ROE
    if filters.get("roe_min") is not None:
        df = df[df["return_on_equity_pct"] >= filters["roe_min"]]

    # Debt to Equity (skip Financials)
    if filters.get("debt_to_equity_max") is not None:
        mask = (df["broad_sector"] == "Financials") | (
            df["debt_to_equity"] <= filters["debt_to_equity_max"]
        )
        df = df[mask]

    # Free Cash Flow
    if filters.get("free_cash_flow_min") is not None:
        df = df[df["free_cash_flow_cr"] >= filters["free_cash_flow_min"]]

    # Revenue CAGR
    if filters.get("revenue_cagr_5yr_min") is not None:
        df = df[df["revenue_cagr_5yr"] >= filters["revenue_cagr_5yr_min"]]

    # PAT CAGR
    if filters.get("pat_cagr_5yr_min") is not None:
        df = df[df["pat_cagr_5yr"] >= filters["pat_cagr_5yr_min"]]

    # Operating Profit Margin
    if filters.get("operating_profit_margin_min") is not None:
        df = df[
            df["operating_profit_margin_pct"] >= filters["operating_profit_margin_min"]
        ]

    # P/E
    if filters.get("pe_max") is not None:
        df = df[df["price_to_earnings"] <= filters["pe_max"]]

    # P/B
    if filters.get("pb_max") is not None:
        df = df[df["price_to_book"] <= filters["pb_max"]]

    # Dividend Yield
    if filters.get("dividend_yield_min") is not None:
        df = df[df["dividend_yield_pct"] >= filters["dividend_yield_min"]]

    # Interest Coverage (Debt Free = infinity)
    if filters.get("interest_coverage_min") is not None:
        icr = df["interest_coverage"].replace("Debt Free", float("inf"))
        icr = pd.to_numeric(icr, errors="coerce")

        df = df[icr >= filters["interest_coverage_min"]]

    # Market Cap
    if filters.get("market_cap_min") is not None:
        df = df[df["market_cap_cr"] >= filters["market_cap_min"]]

    # Net Profit
    if filters.get("net_profit_min") is not None:
        df = df[df["net_profit"] >= filters["net_profit_min"]]

    # EPS CAGR
    if filters.get("eps_cagr_5yr_min") is not None:
        df = df[df["eps_cagr_5yr"] >= filters["eps_cagr_5yr_min"]]

    # Asset Turnover
    if filters.get("asset_turnover_min") is not None:
        df = df[df["asset_turnover"] >= filters["asset_turnover_min"]]

    # Sales
    if filters.get("sales_min") is not None:
        df = df[df["sales"] >= filters["sales_min"]]

    return df


def calculate_composite_score(df):
    """
    Add a simple composite_quality_score column.
    (Will be replaced with weighted scoring on Day 17.)
    """

    metrics = [
        "return_on_equity_pct",
        "return_on_capital_employed_pct",
        "net_profit_margin_pct",
        "revenue_cagr_5yr",
        "pat_cagr_5yr",
        "free_cash_flow_cr",
    ]

    # Ensure columns exist
    available_metrics = [col for col in metrics if col in df.columns]

    # Fill missing values
    df[available_metrics] = df[available_metrics].fillna(0)

    # Simple average score
    df["composite_quality_score"] = 0.0
    return df


def run_screener(config_path, db_path):
    """
    Main function to run the financial screener.
    """

    # Load screener configuration
    config = load_config(config_path)

    # Load financial ratios from SQLite
    df = load_financial_ratios(db_path)

    # Apply all threshold filters
    df = apply_filters(df, config["filters"])

    # Add composite quality score
    df = calculate_composite_score(df)

    # Sort by score (highest first)
    df = df.sort_values(by="composite_quality_score", ascending=False)

    return df


if __name__ == "__main__":
    config_path = "config/screener_config.yaml"
    db_path = "data/db/nifty100.db"

    result = run_screener(config_path, db_path)

    print(
        result[
            [
                "company_id",
                "year",
                "return_on_equity_pct",
                "return_on_capital_employed_pct",
                "net_profit_margin_pct",
                "revenue_cagr_5yr",
                "pat_cagr_5yr",
                "free_cash_flow_cr",
                "composite_quality_score",
            ]
        ].head(10)
    )

    metrics = [
        "return_on_equity_pct",
        "return_on_capital_employed_pct",
        "net_profit_margin_pct",
        "revenue_cagr_5yr",
        "pat_cagr_5yr",
        "free_cash_flow_cr",
    ]

    print(result[metrics].max())

    print(result.head())
    print(result[["company_id", "year", "composite_quality_score"]].head(10))
    print(f"\nCompanies found: {len(result)}")
