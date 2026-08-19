"""
Day 31 — Cash Flow Intelligence Module

Implements:
    - CFO Quality Score: 5-year average CFO/PAT
    - CFO Quality labels
    - CapEx Intensity: abs(CFI) / Sales * 100
    - CapEx labels
    - 5-year FCF CAGR
    - FCF conversion percentage
    - Latest-year distress signal
    - Latest-year deleveraging flag
    - Capital allocation label

Outputs:
    output/cashflow_intelligence.xlsx
    output/distress_alerts.csv
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

# =====================================================================
# PATHS / CONFIGURATION
# =====================================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "db" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"

INTELLIGENCE_FILE = OUTPUT_DIR / "cashflow_intelligence.xlsx"
DISTRESS_FILE = OUTPUT_DIR / "distress_alerts.csv"


# =====================================================================
# DATABASE
# =====================================================================


def load_cashflow_data() -> pd.DataFrame:
    """Load and combine cash-flow, P&L, balance-sheet and sector data."""

    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")

    query = """
    WITH pl AS (
        SELECT
            company_id,
            year,
            MAX(sales) AS sales,
            MAX(net_profit) AS net_profit
        FROM profitandloss
        GROUP BY company_id, year
    ),

    cf AS (
        SELECT
            company_id,
            year,
            MAX(operating_activity) AS cfo,
            MAX(investing_activity) AS cfi,
            MAX(financing_activity) AS cff,
            MAX(net_cash_flow) AS net_cash_flow
        FROM cashflow
        GROUP BY company_id, year
    ),

    bs AS (
        SELECT
            company_id,
            year,
            MAX(borrowings) AS borrowings
        FROM balancesheet
        GROUP BY company_id, year
    ),

    sector_map AS (
        SELECT
            company_id,
            MAX(broad_sector) AS sector
        FROM sectors
        GROUP BY company_id
    ),

    kpi AS (
        SELECT
            company_id,
            year,
            MAX(fcf) AS stored_fcf
        FROM cashflow_kpis
        GROUP BY company_id, year
    )

    SELECT
        cf.company_id,
        cf.year,
        sm.sector,
        pl.sales,
        pl.net_profit,
        cf.cfo,
        cf.cfi,
        cf.cff,
        cf.net_cash_flow,
        bs.borrowings,
        kpi.stored_fcf
    FROM cf
    LEFT JOIN pl
        ON cf.company_id = pl.company_id
        AND cf.year = pl.year
    LEFT JOIN bs
        ON cf.company_id = bs.company_id
        AND cf.year = bs.year
    LEFT JOIN sector_map sm
        ON cf.company_id = sm.company_id
    LEFT JOIN kpi
        ON cf.company_id = kpi.company_id
        AND cf.year = kpi.year
    ORDER BY
        cf.company_id,
        CAST(cf.year AS INTEGER)
    """

    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql_query(query, conn)

    if df.empty:
        raise RuntimeError("Cash-flow query returned zero rows.")

    numeric_columns = [
        "year",
        "sales",
        "net_profit",
        "cfo",
        "cfi",
        "cff",
        "net_cash_flow",
        "borrowings",
        "stored_fcf",
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df["company_id"] = df["company_id"].astype(str).str.strip().str.upper()

    df["year"] = pd.to_numeric(df["year"], errors="coerce")

    # TTM is not used for historical CAGR / consecutive-year calculations.
    df["is_numeric_year"] = df["year"].notna()

    df = df[df["is_numeric_year"]].copy()
    df["year"] = df["year"].astype(int)

    # Prefer the existing FCF KPI when available.
    # Otherwise use CFO + CFI, which is the standard project FCF definition.
    df["fcf"] = df["stored_fcf"].combine_first(df["cfo"] + df["cfi"])

    df = (
        df.sort_values(["company_id", "year"])
        .drop_duplicates(["company_id", "year"], keep="last")
        .reset_index(drop=True)
    )

    return df


# =====================================================================
# HELPERS
# =====================================================================


def classify_cfo_quality(score: float | None) -> str:
    if pd.isna(score):
        return "Insufficient Data"

    if score > 1.0:
        return "High Quality"

    if score >= 0.5:
        return "Moderate"

    return "Accrual Risk"


def classify_capex_intensity(value: float | None) -> str:
    if pd.isna(value):
        return "Insufficient Data"

    if value < 3:
        return "Asset Light"

    if value <= 8:
        return "Moderate"

    return "Capital Intensive"


def safe_ratio(numerator, denominator):
    if pd.isna(numerator) or pd.isna(denominator):
        return np.nan

    if float(denominator) == 0:
        return np.nan

    return float(numerator) / float(denominator)


def cagr(start_value, end_value, years: int = 5):
    """
    CAGR for positive starting and ending FCF.

    FCF can be negative, so CAGR is only mathematically meaningful
    when both endpoint values are positive.
    """
    if pd.isna(start_value) or pd.isna(end_value):
        return np.nan

    start_value = float(start_value)
    end_value = float(end_value)

    if start_value <= 0 or end_value <= 0:
        return np.nan

    return ((end_value / start_value) ** (1 / years) - 1) * 100


def latest_five_years(company_df: pd.DataFrame) -> pd.DataFrame:
    """
    Return the latest five consecutive numeric financial years.

    If the latest five available years are not consecutive, return
    an empty DataFrame so CAGR / average calculations are not based
    on a broken historical sequence.
    """
    data = company_df.sort_values("year").drop_duplicates("year").copy()

    if len(data) < 5:
        return pd.DataFrame()

    recent = data.tail(5)

    years = recent["year"].astype(int).tolist()

    if any(years[i] != years[i - 1] + 1 for i in range(1, len(years))):
        return pd.DataFrame()

    return recent


def calculate_cfo_quality(company_df: pd.DataFrame) -> float:
    """
    Average CFO/PAT over the latest five consecutive years.

    Years where PAT is zero are excluded because the ratio is undefined.
    """
    recent = latest_five_years(company_df)

    if recent.empty:
        return np.nan

    ratios = []

    for _, row in recent.iterrows():
        ratio = safe_ratio(row["cfo"], row["net_profit"])

        if pd.notna(ratio) and np.isfinite(ratio):
            ratios.append(ratio)

    if not ratios:
        return np.nan

    return float(np.mean(ratios))


def calculate_capex_intensity(company_df: pd.DataFrame) -> float:
    """
    Latest-year CapEx intensity:
        abs(investing_activity) / sales * 100
    """
    latest = company_df.sort_values("year").iloc[-1]

    sales = latest["sales"]
    cfi = latest["cfi"]

    if pd.isna(sales) or pd.isna(cfi) or float(sales) == 0:
        return np.nan

    return abs(float(cfi)) / abs(float(sales)) * 100


def calculate_fcf_cagr(company_df: pd.DataFrame) -> float:
    """Calculate 5-year FCF CAGR using the latest five consecutive years."""

    recent = latest_five_years(company_df)

    if recent.empty:
        return np.nan

    start_fcf = recent.iloc[0]["fcf"]
    end_fcf = recent.iloc[-1]["fcf"]

    return cagr(start_fcf, end_fcf, years=4)


def calculate_fcf_conversion(company_df: pd.DataFrame) -> float:
    """
    FCF conversion percentage for the latest year:
        FCF / PAT * 100
    """
    latest = company_df.sort_values("year").iloc[-1]

    fcf = latest["fcf"]
    pat = latest["net_profit"]

    if pd.isna(fcf) or pd.isna(pat) or float(pat) == 0:
        return np.nan

    return float(fcf) / float(pat) * 100


def detect_distress(company_df: pd.DataFrame) -> bool:
    """
    Distress:
        latest CFO < 0 AND latest CFF > 0
    """
    latest = company_df.sort_values("year").iloc[-1]

    return bool(
        pd.notna(latest["cfo"])
        and pd.notna(latest["cff"])
        and float(latest["cfo"]) < 0
        and float(latest["cff"]) > 0
    )


def detect_deleveraging(company_df: pd.DataFrame) -> bool:
    """
    Deleveraging:
        latest CFF < 0 AND latest borrowings < previous-year borrowings.
    """
    data = company_df.sort_values("year").dropna(subset=["borrowings"])

    if len(data) < 2:
        return False

    latest = data.iloc[-1]
    previous = data.iloc[-2]

    return bool(
        pd.notna(latest["cff"])
        and float(latest["cff"]) < 0
        and float(latest["borrowings"]) < float(previous["borrowings"])
    )


def capital_allocation_label(
    distress_flag: bool,
    deleveraging_flag: bool,
    capex_label: str,
    fcf_conversion_pct: float | None,
) -> str:
    """
    Compact interpretation of the company's latest cash allocation.

    Priority:
        1. Distress
        2. Deleveraging
        3. Capital intensive
        4. Asset light + strong conversion
        5. Moderate / balanced
    """
    if distress_flag:
        return "Distress / External Financing"

    if deleveraging_flag:
        return "Deleveraging"

    if capex_label == "Capital Intensive":
        return "Capital Intensive Investment"

    if (
        capex_label == "Asset Light"
        and pd.notna(fcf_conversion_pct)
        and fcf_conversion_pct > 100
    ):
        return "Cash Generative / Asset Light"

    if capex_label == "Asset Light":
        return "Asset Light"

    if capex_label == "Moderate":
        return "Balanced Capital Allocation"

    return "Insufficient Data"


# =====================================================================
# GENERATION
# =====================================================================


def generate_intelligence(df: pd.DataFrame) -> pd.DataFrame:
    rows = []

    for company_id, company_df in df.groupby(
        "company_id",
        sort=True,
    ):
        company_df = (
            company_df.sort_values("year")
            .drop_duplicates("year", keep="last")
            .reset_index(drop=True)
        )

        latest = company_df.iloc[-1]

        cfo_quality_score = calculate_cfo_quality(company_df)
        capex_intensity_pct = calculate_capex_intensity(company_df)
        fcf_cagr_5yr = calculate_fcf_cagr(company_df)
        fcf_conversion_pct = calculate_fcf_conversion(company_df)

        distress_flag = detect_distress(company_df)
        deleveraging_flag = detect_deleveraging(company_df)

        cfo_quality_label = classify_cfo_quality(cfo_quality_score)

        capex_label = classify_capex_intensity(capex_intensity_pct)

        capital_label = capital_allocation_label(
            distress_flag,
            deleveraging_flag,
            capex_label,
            fcf_conversion_pct,
        )

        rows.append(
            {
                "company_id": company_id,
                "sector": latest.get("sector"),
                "cfo_quality_score": cfo_quality_score,
                "cfo_quality_label": cfo_quality_label,
                "capex_intensity_pct": capex_intensity_pct,
                "capex_label": capex_label,
                "fcf_cagr_5yr": fcf_cagr_5yr,
                "fcf_conversion_pct": fcf_conversion_pct,
                "distress_flag": distress_flag,
                "deleveraging_flag": deleveraging_flag,
                "capital_allocation_label": capital_label,
            }
        )

    return pd.DataFrame(rows)


# =====================================================================
# DISTRESS ALERTS
# =====================================================================


def generate_distress_alerts(
    df: pd.DataFrame,
    intelligence_df: pd.DataFrame,
) -> pd.DataFrame:
    """Create the requested distress-alert CSV."""

    distress_companies = set(
        intelligence_df.loc[
            intelligence_df["distress_flag"],
            "company_id",
        ]
    )

    rows = []

    for company_id in sorted(distress_companies):
        company_df = df[df["company_id"] == company_id].sort_values("year")

        latest = company_df.iloc[-1]

        rows.append(
            {
                "company_id": company_id,
                "sector": latest.get("sector"),
                "year": int(latest["year"]),
                "cfo": latest["cfo"],
                "cff": latest["cff"],
                "latest_net_profit": latest["net_profit"],
            }
        )

    return pd.DataFrame(
        rows,
        columns=[
            "company_id",
            "sector",
            "year",
            "cfo",
            "cff",
            "latest_net_profit",
        ],
    )


# =====================================================================
# VALIDATION
# =====================================================================


def validate_outputs(
    source_df: pd.DataFrame,
    intelligence_df: pd.DataFrame,
    distress_df: pd.DataFrame,
) -> None:
    print("\n" + "=" * 70)
    print("DAY 31 ACCEPTANCE VALIDATION")
    print("=" * 70)

    with sqlite3.connect(DB_PATH) as conn:
        companies_df = pd.read_sql_query(
            """
            SELECT id
            FROM companies
            WHERE id IS NOT NULL
            """,
            conn,
        )

    expected = set(companies_df["id"].astype(str).str.strip().str.upper())

    generated = set(intelligence_df["company_id"].astype(str).str.strip().str.upper())

    required_columns = {
        "company_id",
        "sector",
        "cfo_quality_score",
        "cfo_quality_label",
        "capex_intensity_pct",
        "capex_label",
        "fcf_cagr_5yr",
        "fcf_conversion_pct",
        "distress_flag",
        "deleveraging_flag",
        "capital_allocation_label",
    }

    missing_columns = required_columns - set(intelligence_df.columns)

    duplicates = intelligence_df[
        intelligence_df.duplicated(
            subset=["company_id"],
            keep=False,
        )
    ]

    valid_cfo_labels = {
        "High Quality",
        "Moderate",
        "Accrual Risk",
        "Insufficient Data",
    }

    valid_capex_labels = {
        "Asset Light",
        "Moderate",
        "Capital Intensive",
        "Insufficient Data",
    }

    invalid_cfo_labels = intelligence_df[
        ~intelligence_df["cfo_quality_label"].isin(valid_cfo_labels)
    ]

    invalid_capex_labels = intelligence_df[
        ~intelligence_df["capex_label"].isin(valid_capex_labels)
    ]

    missing_companies = expected - generated

    distress_source = set()

    for company_id, company_df in source_df.groupby("company_id"):
        if detect_distress(company_df):
            distress_source.add(company_id)

    distress_output = set(distress_df["company_id"] if not distress_df.empty else [])

    distress_mismatch = distress_source ^ distress_output

    print(f"Expected companies       : {len(expected)}")
    print(f"Generated companies      : {len(generated)}")
    print(f"Generated records        : {len(intelligence_df)}")
    print(f"Distress alerts          : {len(distress_df)}")
    print(f"Duplicate company rows   : {len(duplicates)}")
    print(f"Missing columns          : {len(missing_columns)}")
    print(f"Invalid CFO labels       : {len(invalid_cfo_labels)}")
    print(f"Invalid CapEx labels     : {len(invalid_capex_labels)}")
    print(f"Distress mismatches      : {len(distress_mismatch)}")

    if missing_columns:
        raise ValueError(f"Missing columns: {sorted(missing_columns)}")

    if missing_companies:
        raise ValueError(
            f"Companies missing from intelligence output: {sorted(missing_companies)}"
        )

    if not duplicates.empty:
        raise ValueError("Duplicate company rows found.")

    if not invalid_cfo_labels.empty:
        raise ValueError("Invalid CFO quality labels found.")

    if not invalid_capex_labels.empty:
        raise ValueError("Invalid CapEx labels found.")

    if distress_mismatch:
        raise ValueError("Distress alert output does not match distress flags.")

    print("\n✓ Company coverage validation PASSED")
    print("✓ Required columns validation PASSED")
    print("✓ CFO quality labels validation PASSED")
    print("✓ CapEx labels validation PASSED")
    print("✓ Distress signal validation PASSED")
    print("✓ Day 31 acceptance criteria PASSED")


# =====================================================================
# SUMMARY
# =====================================================================


def print_summary(
    intelligence_df: pd.DataFrame,
    distress_df: pd.DataFrame,
) -> None:
    print("\n" + "=" * 70)
    print("DAY 31 CASH FLOW INTELLIGENCE SUMMARY")
    print("=" * 70)

    print(f"Companies analysed      : {len(intelligence_df)}")

    print(f"Distress alerts         : {len(distress_df)}")

    print(
        f"Deleveraging companies  : {int(intelligence_df['deleveraging_flag'].sum())}"
    )

    print("\nCFO quality distribution:")
    print(intelligence_df["cfo_quality_label"].value_counts().sort_index().to_string())

    print("\nCapEx distribution:")
    print(intelligence_df["capex_label"].value_counts().sort_index().to_string())

    print("\nCapital allocation distribution:")
    print(
        intelligence_df["capital_allocation_label"]
        .value_counts()
        .sort_index()
        .to_string()
    )

    if not distress_df.empty:
        print("\nDistress alerts:")
        print(
            distress_df[
                [
                    "company_id",
                    "sector",
                    "year",
                    "cfo",
                    "cff",
                    "latest_net_profit",
                ]
            ].to_string(index=False)
        )
    else:
        print("\nDistress alerts:")
        print("None")


# =====================================================================
# MAIN
# =====================================================================


def main() -> None:
    print("=" * 70)
    print("DAY 31 — CASH FLOW INTELLIGENCE MODULE")
    print("=" * 70)

    print(f"Database: {DB_PATH}")
    print(f"Excel   : {INTELLIGENCE_FILE}")
    print(f"Alerts  : {DISTRESS_FILE}")

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("\nLoading cash-flow data...")

    df = load_cashflow_data()

    print(f"Loaded records : {len(df)}")
    print(f"Companies      : {df['company_id'].nunique()}")
    print(f"Year range     : {df['year'].min()} - {df['year'].max()}")

    print("\nGenerating cash-flow intelligence...")

    intelligence_df = generate_intelligence(df)

    distress_df = generate_distress_alerts(
        df,
        intelligence_df,
    )

    # Excel output
    intelligence_df.to_excel(
        INTELLIGENCE_FILE,
        index=False,
    )

    # Distress output
    distress_df.to_csv(
        DISTRESS_FILE,
        index=False,
    )

    print(f"\nGenerated intelligence rows: {len(intelligence_df)}")

    print(f"Saved Excel: {INTELLIGENCE_FILE}")

    print(f"Saved alerts: {DISTRESS_FILE}")

    validate_outputs(
        df,
        intelligence_df,
        distress_df,
    )

    print_summary(
        intelligence_df,
        distress_df,
    )

    print("\n" + "=" * 70)
    print("DAY 31 COMPLETED SUCCESSFULLY")
    print("=" * 70)


if __name__ == "__main__":
    main()
