"""Parse qualitative CAGR/percentage text from analysis.xlsx."""

from __future__ import annotations

import logging
import re
import sqlite3
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

ANALYSIS_PATH = PROJECT_ROOT / "data" / "processed" / "analysis_cleaned.xlsx"
DB_PATH = PROJECT_ROOT / "data" / "db" / "nifty100.db"

OUTPUT_DIR = PROJECT_ROOT / "output"

PARSED_OUTPUT = OUTPUT_DIR / "analysis_parsed.csv"
FAILURE_OUTPUT = OUTPUT_DIR / "parse_failures.csv"
CROSS_VALIDATION_OUTPUT = OUTPUT_DIR / "cross_validation.csv"


# ---------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------

logger = logging.getLogger(__name__)

if not logging.getLogger().handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )


# ---------------------------------------------------------------------
# Parser configuration
# ---------------------------------------------------------------------

TARGET_FIELDS = {
    "compounded_sales_growth": "compounded_sales_growth",
    "compounded_profit_growth": "compounded_profit_growth",
    "stock_price_cagr": "stock_price_cagr",
    "roe": "roe",
}

PERCENT_PATTERN = re.compile(r"(\d+)\s*Years?:?\s*([\d.]+)%")


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------


def normalise_column_name(column: object) -> str:
    """Normalise a DataFrame column name for matching."""
    return str(column).strip().lower().replace(" ", "_")


def load_analysis_data(path: Path = ANALYSIS_PATH) -> pd.DataFrame:
    """Load analysis.xlsx and normalise its column names."""
    if not path.exists():
        raise FileNotFoundError(f"Analysis file not found: {path}")

    df = pd.read_excel(path)

    df.columns = [normalise_column_name(column) for column in df.columns]

    if "company_id" not in df.columns:
        raise ValueError("analysis.xlsx must contain a company_id column")

    return df


def parse_text_value(value: object) -> tuple[int | None, float | None]:
    """Extract period and percentage value from analysis text."""
    if pd.isna(value):
        return None, None

    text = str(value).strip()

    match = PERCENT_PATTERN.search(text)

    if not match:
        return None, None

    period_years = int(match.group(1))
    value_pct = float(match.group(2))

    return period_years, value_pct


def parse_analysis(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parse target analysis fields and return parsed rows and failures."""

    parsed_rows: list[dict] = []
    failures: list[dict] = []

    for _, row in df.iterrows():
        company_id = str(row["company_id"]).strip().upper()

        for field, metric_type in TARGET_FIELDS.items():
            if field not in df.columns:
                logger.warning(
                    "Missing target column '%s' in analysis.xlsx",
                    field,
                )
                continue

            raw_value = row[field]

            if pd.isna(raw_value):
                continue

            text = str(raw_value).strip()

            period_years, value_pct = parse_text_value(text)

            if period_years is None or value_pct is None:
                failures.append(
                    {
                        "company_id": company_id,
                        "metric_type": metric_type,
                        "raw_text": text,
                        "reason": "Regex pattern did not match",
                    }
                )
                continue

            parsed_rows.append(
                {
                    "company_id": company_id,
                    "metric_type": metric_type,
                    "period_years": period_years,
                    "value_pct": value_pct,
                }
            )

    parsed_df = pd.DataFrame(
        parsed_rows,
        columns=[
            "company_id",
            "metric_type",
            "period_years",
            "value_pct",
        ],
    )

    failures_df = pd.DataFrame(
        failures,
        columns=[
            "company_id",
            "metric_type",
            "raw_text",
            "reason",
        ],
    )

    return parsed_df, failures_df


# ---------------------------------------------------------------------
# CAGR cross-validation
# ---------------------------------------------------------------------


def load_ratio_engine_data(
    db_path: Path = DB_PATH,
) -> pd.DataFrame:
    """Load Ratio Engine CAGR values from SQLite."""

    if not db_path.exists():
        raise FileNotFoundError(f"Database not found: {db_path}")

    query = """
    SELECT
        company_id,
        year,
        revenue_cagr_3yr,
        revenue_cagr_5yr,
        pat_cagr_5yr
    FROM financial_ratios
"""

    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query(query, conn)

    return df


def get_latest_ratio_values(
    ratio_df: pd.DataFrame,
) -> pd.DataFrame:
    """Return the latest Ratio Engine record for each company."""

    if ratio_df.empty:
        return ratio_df

    ratio_df = ratio_df.copy()

    ratio_df["year"] = pd.to_numeric(
        ratio_df["year"],
        errors="coerce",
    )

    ratio_df = ratio_df.sort_values(["company_id", "year"])

    return ratio_df.drop_duplicates(
        subset=["company_id"],
        keep="last",
    ).reset_index(drop=True)


def cross_validate_cagr(
    parsed_df: pd.DataFrame,
    ratio_df: pd.DataFrame,
) -> pd.DataFrame:
    """Compare parsed CAGR values against Ratio Engine values."""

    if parsed_df.empty:
        return pd.DataFrame(
            columns=[
                "company_id",
                "metric_type",
                "period_years",
                "parsed_value_pct",
                "computed_value_pct",
                "divergence_pct",
                "manual_review",
                "reason",
            ]
        )

    latest = get_latest_ratio_values(ratio_df)

    validation_rows: list[dict] = []

    for _, row in parsed_df.iterrows():
        metric = row["metric_type"]

        cagr_column_map = {
            "compounded_sales_growth": {
                3: "revenue_cagr_3yr",
                5: "revenue_cagr_5yr",
            },
            "compounded_profit_growth": {
                5: "pat_cagr_5yr",
            },
        }

        if metric not in cagr_column_map:
            continue

        period_years = int(row["period_years"])

        computed_column = cagr_column_map[metric].get(period_years)

        if computed_column is None:
            validation_rows.append(
                {
                    "company_id": row["company_id"],
                    "metric_type": metric,
                    "period_years": period_years,
                    "parsed_value_pct": row["value_pct"],
                    "computed_value_pct": None,
                    "divergence_pct": None,
                    "manual_review": True,
                    "reason": (
                        f"Ratio Engine does not contain {period_years}-year {metric}"
                    ),
                }
            )
            continue

        company_id = row["company_id"]

        company_rows = latest[
            latest["company_id"].astype(str).str.upper() == company_id
        ]

        if company_rows.empty:
            validation_rows.append(
                {
                    "company_id": company_id,
                    "metric_type": metric,
                    "period_years": row["period_years"],
                    "parsed_value_pct": row["value_pct"],
                    "computed_value_pct": None,
                    "divergence_pct": None,
                    "manual_review": True,
                    "reason": "Company not found in Ratio Engine",
                }
            )
            continue

        computed_value = company_rows.iloc[0][computed_column]

        if pd.isna(computed_value):
            validation_rows.append(
                {
                    "company_id": company_id,
                    "metric_type": metric,
                    "period_years": row["period_years"],
                    "parsed_value_pct": row["value_pct"],
                    "computed_value_pct": None,
                    "divergence_pct": None,
                    "manual_review": True,
                    "reason": "Computed CAGR unavailable",
                }
            )
            continue

        parsed_value = float(row["value_pct"])
        computed_value = float(computed_value)

        # Relative divergence.
        if computed_value == 0:
            divergence_pct = 0.0 if parsed_value == 0 else float("inf")
        else:
            divergence_pct = (
                abs(parsed_value - computed_value) / abs(computed_value) * 100
            )

        manual_review = divergence_pct > 5.0

        validation_rows.append(
            {
                "company_id": company_id,
                "metric_type": metric,
                "period_years": row["period_years"],
                "parsed_value_pct": parsed_value,
                "computed_value_pct": computed_value,
                "divergence_pct": round(divergence_pct, 2),
                "manual_review": manual_review,
                "reason": (
                    "Divergence > 5%" if manual_review else "Within 5% tolerance"
                ),
            }
        )

    return pd.DataFrame(validation_rows)


# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------


def main() -> None:
    """Run analysis parser and CAGR cross-validation."""

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    logger.info("Starting Day 29 NLP analysis parser")

    # -------------------------------------------------------------
    # Step 1 — Load analysis.xlsx
    # -------------------------------------------------------------

    analysis_df = load_analysis_data()

    logger.info(
        "Loaded analysis.xlsx: %d rows, %d columns",
        len(analysis_df),
        len(analysis_df.columns),
    )

    # -------------------------------------------------------------
    # Step 2 — Parse target fields
    # -------------------------------------------------------------

    parsed_df, failures_df = parse_analysis(analysis_df)

    parsed_df.to_csv(
        PARSED_OUTPUT,
        index=False,
    )

    failures_df.to_csv(
        FAILURE_OUTPUT,
        index=False,
    )

    logger.info(
        "Parsed records: %d",
        len(parsed_df),
    )

    logger.info(
        "Parse failures: %d",
        len(failures_df),
    )

    # -------------------------------------------------------------
    # Step 3 — Cross-validation
    # -------------------------------------------------------------

    try:
        ratio_df = load_ratio_engine_data()

        validation_df = cross_validate_cagr(
            parsed_df,
            ratio_df,
        )

        validation_df.to_csv(
            CROSS_VALIDATION_OUTPUT,
            index=False,
        )

        review_count = (
            int(validation_df["manual_review"].sum()) if not validation_df.empty else 0
        )

        logger.info(
            "Cross-validation records: %d",
            len(validation_df),
        )

        logger.info(
            "Manual review flags (>5%%): %d",
            review_count,
        )

    except Exception:
        logger.exception("CAGR cross-validation failed")

    # -------------------------------------------------------------
    # Summary
    # -------------------------------------------------------------

    logger.info("Day 29 NLP parser completed")
    logger.info(
        "Parsed output: %s",
        PARSED_OUTPUT,
    )
    logger.info(
        "Failure output: %s",
        FAILURE_OUTPUT,
    )
    logger.info(
        "Cross-validation output: %s",
        CROSS_VALIDATION_OUTPUT,
    )


if __name__ == "__main__":
    main()
