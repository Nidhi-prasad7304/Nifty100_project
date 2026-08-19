import pandas as pd


def calculate_quality_score(row):
    score = 0

    if pd.notna(row["return_on_equity_pct"]):
        if row["return_on_equity_pct"] >= 20:
            score += 20
        elif row["return_on_equity_pct"] >= 15:
            score += 15
        elif row["return_on_equity_pct"] >= 10:
            score += 10

    if pd.notna(row["debt_to_equity"]):
        if row["debt_to_equity"] <= 0.5:
            score += 20
        elif row["debt_to_equity"] <= 1:
            score += 10

    if pd.notna(row["interest_coverage"]):
        if row["interest_coverage"] >= 5:
            score += 20
        elif row["interest_coverage"] >= 3:
            score += 10

    if pd.notna(row["net_profit_margin_pct"]):
        if row["net_profit_margin_pct"] >= 15:
            score += 20
        elif row["net_profit_margin_pct"] >= 10:
            score += 10

    if pd.notna(row["revenue_cagr_5yr"]):
        if row["revenue_cagr_5yr"] >= 15:
            score += 20
        elif row["revenue_cagr_5yr"] >= 10:
            score += 10

    return score
