"""
Day 17 - Composite Quality Score Engine
========================================

Calculates the Day 17 composite quality score.

COMPOSITE STRUCTURE
-------------------

Profitability = 35%
    ROE  = 15%
    ROCE = 10%
    NPM  = 10%

Cash Quality = 30%
    FCF CAGR       = 15%
    CFO/PAT ratio  = 10%
    FCF positive   = 5%

Growth = 20%
    Revenue CAGR 5Y = 10%
    PAT CAGR 5Y     = 10%

Leverage = 15%
    D/E score = 10%
    ICR score = 5%

TOTAL = 100%

NORMALISATION
-------------

Every metric is:

    1. Converted to numeric
    2. P10/P90 calculated
    3. Values capped at P10/P90
    4. Scaled to 0-100

Higher is better:

    score = ((value - P10) / (P90 - P10)) * 100

Lower is better:

    score = ((P90 - value) / (P90 - P10)) * 100

D/E is lower-is-better.

SECTOR RELATIVE SCORE
---------------------

The weighted raw score is calculated first.

Then the raw score is independently P10/P90-normalised
inside every broad_sector.

The resulting value is:

    composite_quality_score

Range:

    0 - 100

IMPORTANT
---------

This module does NOT:
    - delete rows
    - deduplicate rows
    - modify SQLite
    - calculate FCF CAGR
    - calculate CFO/PAT
    - calculate FCF positive flag

Those preparation operations belong to composite_preparation.py.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from src.analytics.composite_preparation import (
    prepare_composite_data,
)

# ============================================================
# DATABASE
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "data" / "db" / "nifty100.db"


# ============================================================
# METRIC DIRECTIONS
# ============================================================

HIGHER_IS_BETTER = {
    # Profitability
    "return_on_equity_pct": True,
    "return_on_capital_employed_pct": True,
    "net_profit_margin_pct": True,
    # Cash Quality
    "fcf_cagr": True,
    "cfo_pat_ratio": True,
    "fcf_positive_flag": True,
    # Growth
    "revenue_cagr_5yr": True,
    "pat_cagr_5yr": True,
    # Leverage
    # D/E is handled separately because lower is better.
    "de_score": True,
    # Interest coverage
    "icr_score": True,
}


# ============================================================
# COMPOSITE WEIGHTS
# ============================================================

SCORE_WEIGHTS = {
    # -------------------------
    # Profitability = 35%
    # -------------------------
    "return_on_equity_pct_score": 0.15,
    "return_on_capital_employed_pct_score": 0.10,
    "net_profit_margin_pct_score": 0.10,
    # -------------------------
    # Cash Quality = 30%
    # -------------------------
    "fcf_cagr_score": 0.15,
    "cfo_pat_ratio_score": 0.10,
    "fcf_positive_flag_score": 0.05,
    # -------------------------
    # Growth = 20%
    # -------------------------
    "revenue_cagr_5yr_score": 0.10,
    "pat_cagr_5yr_score": 0.10,
    # -------------------------
    # Leverage = 15%
    # -------------------------
    "de_score": 0.10,
    "icr_score": 0.05,
}


# ============================================================
# WEIGHT VALIDATION
# ============================================================


def validate_weights() -> None:
    """
    Verify that the composite weights total 100%.
    """

    total = sum(SCORE_WEIGHTS.values())

    if not np.isclose(
        total,
        1.0,
    ):
        raise ValueError(f"Composite weights must total 1.0. Current total = {total}")


# ============================================================
# P10/P90 WINSORISATION + NORMALISATION
# ============================================================


def winsorize_and_normalize(
    series: pd.Series,
    higher_is_better: bool = True,
) -> pd.Series:
    """
    Winsorise a metric at P10/P90 and scale to 0-100.

    Higher-is-better:

        P10 -> 0
        P90 -> 100

    Lower-is-better:

        P10 -> 100
        P90 -> 0

    Values below P10 are capped at P10.

    Values above P90 are capped at P90.

    Missing values remain NaN.

    If P10 == P90, all valid observations receive 50.
    """

    numeric = pd.to_numeric(
        series,
        errors="coerce",
    )

    # No usable observations
    if numeric.notna().sum() == 0:
        return pd.Series(
            np.nan,
            index=series.index,
            dtype=float,
        )

    p10 = numeric.quantile(0.10)

    p90 = numeric.quantile(0.90)

    if pd.isna(p10) or pd.isna(p90):
        return pd.Series(
            np.nan,
            index=series.index,
            dtype=float,
        )

    # All values are effectively identical
    if np.isclose(
        p10,
        p90,
    ):
        return pd.Series(
            np.where(
                numeric.notna(),
                50.0,
                np.nan,
            ),
            index=series.index,
            dtype=float,
        )

    # P10/P90 winsorisation
    clipped = numeric.clip(
        lower=p10,
        upper=p90,
    )

    # Higher is better
    if higher_is_better:
        score = ((clipped - p10) / (p90 - p10)) * 100

    # Lower is better
    else:
        score = ((p90 - clipped) / (p90 - p10)) * 100

    return score.clip(
        lower=0,
        upper=100,
    )


# ============================================================
# INPUT VALIDATION
# ============================================================

REQUIRED_COLUMNS = [
    "company_id",
    "year",
    "broad_sector",
    # Profitability
    "return_on_equity_pct",
    "return_on_capital_employed_pct",
    "net_profit_margin_pct",
    # Cash Quality
    "fcf_cagr",
    "cfo_pat_ratio",
    "fcf_positive_flag",
    # Growth
    "revenue_cagr_5yr",
    "pat_cagr_5yr",
    # Leverage
    "debt_to_equity",
    "interest_coverage",
]


def validate_input_columns(
    df: pd.DataFrame,
) -> None:
    """
    Validate all columns required by the composite engine.
    """

    missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]

    if missing:
        raise ValueError(
            "Missing columns required by composite "
            "score engine:\n" + "\n".join(f"  - {column}" for column in missing)
        )


# ============================================================
# INDIVIDUAL METRIC SCORES
# ============================================================


def calculate_metric_scores(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate all ten individual 0-100 metric scores.

    P10/P90 normalisation is performed across the
    complete input DataFrame.
    """

    result = df.copy()

    # ========================================================
    # PROFITABILITY
    # ========================================================

    result["return_on_equity_pct_score"] = winsorize_and_normalize(
        result["return_on_equity_pct"],
        higher_is_better=True,
    )

    result["return_on_capital_employed_pct_score"] = winsorize_and_normalize(
        result["return_on_capital_employed_pct"],
        higher_is_better=True,
    )

    result["net_profit_margin_pct_score"] = winsorize_and_normalize(
        result["net_profit_margin_pct"],
        higher_is_better=True,
    )

    # ========================================================
    # CASH QUALITY
    # ========================================================

    result["fcf_cagr_score"] = winsorize_and_normalize(
        result["fcf_cagr"],
        higher_is_better=True,
    )

    result["cfo_pat_ratio_score"] = winsorize_and_normalize(
        result["cfo_pat_ratio"],
        higher_is_better=True,
    )

    result["fcf_positive_flag_score"] = winsorize_and_normalize(
        result["fcf_positive_flag"],
        higher_is_better=True,
    )

    # ========================================================
    # GROWTH
    # ========================================================

    result["revenue_cagr_5yr_score"] = winsorize_and_normalize(
        result["revenue_cagr_5yr"],
        higher_is_better=True,
    )

    result["pat_cagr_5yr_score"] = winsorize_and_normalize(
        result["pat_cagr_5yr"],
        higher_is_better=True,
    )

    # ========================================================
    # LEVERAGE
    # ========================================================

    # Lower D/E is better.
    result["de_score"] = winsorize_and_normalize(
        result["debt_to_equity"],
        higher_is_better=False,
    )

    # ========================================================
    # INTEREST COVERAGE
    # ========================================================

    # Higher ICR is better.
    result["icr_score"] = winsorize_and_normalize(
        result["interest_coverage"],
        higher_is_better=True,
    )

    return result


# ============================================================
# WEIGHTED COMPOSITE SCORE
# ============================================================


def calculate_composite_score(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate the weighted composite quality score.

    Final score is 0-100.

    Important:
    Individual metric scores are already normalised to 0-100,
    therefore the weighted average is also 0-100.

    Missing metrics are handled by proportionally
    re-normalising the available weights.

    No rows are removed.
    """

    validate_weights()

    validate_input_columns(df)

    result = calculate_metric_scores(df)

    # --------------------------------------------------------
    # Initialise
    # --------------------------------------------------------

    result["composite_raw_score"] = 0.0
    result["_available_weight"] = 0.0

    # --------------------------------------------------------
    # Apply weighted metric scores
    # --------------------------------------------------------

    for score_column, weight in SCORE_WEIGHTS.items():
        valid = result[score_column].notna()

        result.loc[valid, "composite_raw_score"] += (
            result.loc[valid, score_column] * weight
        )

        result.loc[valid, "_available_weight"] += weight

    # --------------------------------------------------------
    # Re-normalise only for rows with missing metrics
    #
    # IMPORTANT:
    # Do NOT multiply by 100 here.
    #
    # The individual scores are already 0-100.
    # --------------------------------------------------------

    valid_weight = result["_available_weight"] > 0

    result["composite_raw_score"] = np.where(
        valid_weight,
        (result["composite_raw_score"] / result["_available_weight"]),
        np.nan,
    )

    # --------------------------------------------------------
    # Keep score safely inside 0-100
    # --------------------------------------------------------

    result["composite_raw_score"] = result["composite_raw_score"].clip(
        lower=0,
        upper=100,
    )

    # --------------------------------------------------------
    # Remove helper column
    # --------------------------------------------------------

    result.drop(
        columns=["_available_weight"],
        inplace=True,
    )

    return result


# ============================================================
# SECTOR RELATIVE SCORE
# ============================================================


def calculate_sector_relative_score(
    df: pd.DataFrame,
    score_column: str = "composite_raw_score",
) -> pd.DataFrame:
    """
    Calculate sector-relative composite score.

    Each broad_sector is normalised independently using
    P10/P90 winsorisation.

    Result:

        composite_quality_score

    Range:

        0-100

    IMPORTANT:
        Rows are preserved.
    """

    if score_column not in df.columns:
        raise ValueError(f"Score column not found: {score_column}")

    if "broad_sector" not in df.columns:
        raise ValueError("Missing broad_sector column.")

    result = df.copy()

    result["composite_quality_score"] = np.nan

    # --------------------------------------------------------
    # Process each sector independently.
    # --------------------------------------------------------

    for _, index in result.groupby(
        "broad_sector",
        dropna=False,
    ).groups.items():

        sector_scores = result.loc[
            index,
            score_column,
        ]

        sector_normalized = winsorize_and_normalize(
            sector_scores,
            higher_is_better=True,
        )

        result.loc[
            index,
            "composite_quality_score",
        ] = sector_normalized

    result["composite_quality_score"] = result["composite_quality_score"].clip(
        lower=0,
        upper=100,
    )

    return result


# ============================================================
# COMPLETE COMPOSITE ENGINE
# ============================================================


def calculate_full_composite_score(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Complete Day 17 composite calculation.

    Steps:

        1. Validate input
        2. Calculate individual metric scores
        3. Calculate weighted raw score
        4. Calculate sector-relative score

    Returns the complete DataFrame.
    """

    result = calculate_composite_score(df)

    result = calculate_sector_relative_score(result)

    return result


# ============================================================
# SUMMARY
# ============================================================


def print_score_summary(
    df: pd.DataFrame,
) -> None:
    """
    Print a Day 17 scoring summary.
    """

    print("\n========== COMPOSITE SCORE SUMMARY ==========")

    print(f"Rows               : {len(df)}")

    print(f"Companies           : {df['company_id'].nunique()}")

    print(f"Raw score available : {df['composite_raw_score'].notna().sum()}")

    print(f"Final score available: {df['composite_quality_score'].notna().sum()}")

    print("\nRaw composite score:")

    print(df["composite_raw_score"].describe())

    print("\nSector-relative score:")

    print(df["composite_quality_score"].describe())

    # --------------------------------------------------------
    # Top companies / observations
    # --------------------------------------------------------

    display_columns = [
        "company_id",
        "year",
        "broad_sector",
        "composite_raw_score",
        "composite_quality_score",
    ]

    available_columns = [column for column in display_columns if column in df.columns]

    print("\n========== TOP 20 ==========")

    print(
        df[available_columns]
        .sort_values(
            "composite_quality_score",
            ascending=False,
            na_position="last",
        )
        .head(20)
        .to_string(index=False)
    )


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    print("Starting Day 17 composite score engine...")

    print(f"Database: {DB_PATH}")

    # --------------------------------------------------------
    # Prepare Day 17 input
    # --------------------------------------------------------

    composite_df = prepare_composite_data(DB_PATH)

    # --------------------------------------------------------
    # Calculate complete score
    # --------------------------------------------------------

    scored_df = calculate_full_composite_score(composite_df)

    # --------------------------------------------------------
    # Print results
    # --------------------------------------------------------

    print_score_summary(scored_df)
