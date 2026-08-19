"""
Day 37 — Cluster Profiling & Statistics

Generates:
    1. output/cluster_profiles.csv
       Mean and median of the 5 Day-36 clustering features per cluster.
    2. reports/correlation_heatmap.png
       Pearson correlation heatmap of 10 core KPIs for the latest year
       across the 92-company universe.
    3. output/outlier_report.csv
       Company/metric rows where sector-level absolute Z-score > 3.
    4. output/portfolio_stats.csv
       P10, P25, P50, P75, P90, Mean and Std for the 10 core KPIs.

Data source:
    data/db/nifty100.db
    output/cluster_labels.csv

Run from project root:
    python src/analytics/cluster_profiling.py
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

# ---------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "db" / "nifty100.db"

OUTPUT_DIR = PROJECT_ROOT / "output"
REPORTS_DIR = PROJECT_ROOT / "reports"

CLUSTER_LABELS_PATH = OUTPUT_DIR / "cluster_labels.csv"
CLUSTER_PROFILE_PATH = OUTPUT_DIR / "cluster_profiles.csv"
OUTLIER_PATH = OUTPUT_DIR / "outlier_report.csv"
PORTFOLIO_STATS_PATH = OUTPUT_DIR / "portfolio_stats.csv"
CORRELATION_HEATMAP_PATH = REPORTS_DIR / "correlation_heatmap.png"


# ---------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------

EXPECTED_COMPANIES = 92
Z_THRESHOLD = 3.0

# Same five features used by Day 36 KMeans.
CLUSTER_FEATURES = [
    "return_on_equity_pct",
    "debt_to_equity",
    "revenue_cagr_5yr",
    "fcf_cagr_5yr",
    "operating_profit_margin_pct",
]

# Ten established core KPIs used by the project's screener/analytics layer.
#
# These are deliberately kept explicit rather than selecting columns
# dynamically, so the Day-37 outputs remain reproducible.
CORE_KPIS = [
    "net_profit_margin_pct",
    "operating_profit_margin_pct",
    "return_on_equity_pct",
    "debt_to_equity",
    "interest_coverage",
    "asset_turnover",
    "free_cash_flow_cr",
    "revenue_cagr_5yr",
    "pat_cagr_5yr",
    "eps_cagr_5yr",
]


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------


def _numeric_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Convert requested columns to numeric, coercing invalid values."""
    result = df.copy()

    for column in columns:
        result[column] = pd.to_numeric(result[column], errors="coerce")

    return result


def _validate_92_companies(df: pd.DataFrame, label: str) -> None:
    """Validate that the dataset contains the complete 92-company universe."""
    count = df["company_id"].nunique()

    if count != EXPECTED_COMPANIES:
        raise ValueError(
            f"{label}: expected {EXPECTED_COMPANIES} unique companies, found {count}."
        )


def _latest_year_rows(df: pd.DataFrame) -> pd.DataFrame:
    """
    Keep one latest-year row per company.

    financial_ratios contains company_id, not company_name.
    Company names are joined later from the companies table.

    If duplicate rows exist for the same company/year, numeric KPI
    values are collapsed using the median.
    """
    data = df.copy()

    # Extract complete four-digit year.
    data["year_num"] = (
        data["year"]
        .astype(str)
        .str.extract(
            r"((?:19|20)\d{2})",
            expand=False,
        )
    )

    data["year_num"] = pd.to_numeric(
        data["year_num"],
        errors="coerce",
    )

    data = data.dropna(subset=["company_id", "year_num"]).copy()

    data["year_num"] = data["year_num"].astype(int)

    # Find latest year for every company.
    latest_year = (
        data.groupby("company_id")["year_num"].max().rename("latest_year").reset_index()
    )

    # Keep only latest-year records.
    data = data.merge(
        latest_year,
        on="company_id",
        how="inner",
    )

    data = data[data["year_num"] == data["latest_year"]].copy()

    # Only aggregate columns that actually exist in financial_ratios.
    numeric_columns = []

    for column in CORE_KPIS + CLUSTER_FEATURES:
        if column in data.columns:
            numeric_columns.append(column)

    # Build aggregation ONLY from columns that are guaranteed to exist.
    aggregations = {column: "median" for column in numeric_columns}

    # Sector comes from financial_ratios / sectors.
    # company_name is intentionally NOT included here.
    aggregation_dict = {
        "year_num": "max",
        **aggregations,
    }

    if "broad_sector" in data.columns:
        aggregation_dict["broad_sector"] = "first"

    result = (
        data.groupby(
            "company_id",
            as_index=False,
        )
        .agg(aggregation_dict)
        .rename(columns={"year_num": "latest_year"})
    )

    return result


# ---------------------------------------------------------------------
# Database loading
# ---------------------------------------------------------------------


def load_latest_kpis() -> pd.DataFrame:
    """
    Load latest-year financial KPIs from financial_ratios.

    The complete companies table is used as the master universe so that
    missing KPI values do not cause companies to disappear.
    """
    conn = sqlite3.connect(DB_PATH)

    try:
        companies = pd.read_sql_query(
            """
            SELECT
                id AS company_id,
                company_name
            FROM companies
            ORDER BY id
            """,
            conn,
        )

        ratios = pd.read_sql_query(
            """
            SELECT *
            FROM financial_ratios
            """,
            conn,
        )

        sectors = pd.read_sql_query(
            """
            SELECT
                company_id,
                broad_sector,
                sub_sector
            FROM sectors
            """,
            conn,
        )
    finally:
        conn.close()

    if companies.empty:
        raise ValueError("companies table is empty.")

    required_columns = [
        "company_id",
        "year",
        "broad_sector",
        *CORE_KPIS,
        *[feature for feature in CLUSTER_FEATURES if feature != "fcf_cagr_5yr"],
    ]

    missing = [column for column in required_columns if column not in ratios.columns]

    if missing:
        raise ValueError(f"financial_ratios is missing required columns: {missing}")

    # financial_ratios is authoritative when sector is available.
    ratios = ratios.copy()

    ratios["broad_sector"] = ratios["broad_sector"].replace("", np.nan)

    if not sectors.empty:
        ratios = ratios.merge(
            sectors[["company_id", "broad_sector"]].rename(
                columns={"broad_sector": "lookup_broad_sector"}
            ),
            on="company_id",
            how="left",
        )

        ratios["broad_sector"] = ratios["broad_sector"].fillna(
            ratios["lookup_broad_sector"]
        )

        ratios = ratios.drop(columns=["lookup_broad_sector"])

    ratios = _numeric_columns(
        ratios,
        [column for column in CORE_KPIS if column in ratios.columns]
        + [column for column in CLUSTER_FEATURES if column in ratios.columns],
    )

    latest = _latest_year_rows(ratios)

    # FCF CAGR is not stored reliably in financial_ratios in all project
    # versions. Reconstruct it from cashflow_kpis when necessary.
    if "fcf_cagr_5yr" not in latest.columns or latest["fcf_cagr_5yr"].isna().all():
        latest = add_fcf_cagr(latest)

    # Start from the master universe to retain all 92 companies.
    result = companies.merge(
        latest,
        on="company_id",
        how="left",
    )

    # company_name comes from the master companies table.
    if "company_name" not in result.columns:
        raise ValueError("company_name was not loaded from the companies table.")

    # If latest ratio data contains no sector, recover it from sectors.
    if not sectors.empty:
        result = result.merge(
            sectors[["company_id", "broad_sector"]].rename(
                columns={"broad_sector": "sector_lookup"}
            ),
            on="company_id",
            how="left",
        )

        result["broad_sector"] = result["broad_sector"].fillna(result["sector_lookup"])

        result = result.drop(columns=["sector_lookup"])

    _validate_92_companies(result, "Latest KPI dataset")

    if len(result) != EXPECTED_COMPANIES:
        raise ValueError(
            f"Latest KPI dataset must contain exactly 92 rows; found {len(result)}."
        )

    return result.sort_values("company_id").reset_index(drop=True)


def add_fcf_cagr(df: pd.DataFrame) -> pd.DataFrame:
    """
    Reconstruct 5-year FCF CAGR from cashflow_kpis.

    Uses the latest available five-year window with positive starting
    and ending FCF. CAGR is expressed as a percentage.
    """
    conn = sqlite3.connect(DB_PATH)

    try:
        cashflow = pd.read_sql_query(
            """
            SELECT
                company_id,
                year,
                fcf
            FROM cashflow_kpis
            WHERE fcf IS NOT NULL
            ORDER BY company_id, year
            """,
            conn,
        )
    finally:
        conn.close()

    records: list[dict[str, object]] = []

    if cashflow.empty:
        df["fcf_cagr_5yr"] = np.nan
        return df

    cashflow["year"] = pd.to_numeric(
        cashflow["year"],
        errors="coerce",
    )
    cashflow["fcf"] = pd.to_numeric(
        cashflow["fcf"],
        errors="coerce",
    )

    cashflow = cashflow.dropna(subset=["company_id", "year", "fcf"]).copy()

    cashflow["year"] = cashflow["year"].astype(int)

    for company_id, company_df in cashflow.groupby("company_id"):
        annual = (
            company_df.groupby(
                "year",
                as_index=False,
            )["fcf"]
            .median()
            .sort_values("year")
        )

        years = annual["year"].tolist()

        if len(years) < 5:
            records.append(
                {
                    "company_id": company_id,
                    "fcf_cagr_5yr": np.nan,
                }
            )
            continue

        value = np.nan

        for end_index in range(
            len(years) - 1,
            3,
            -1,
        ):
            window = years[end_index - 4 : end_index + 1]

            if window[-1] - window[0] != 4:
                continue

            start_fcf = float(
                annual.loc[
                    annual["year"] == window[0],
                    "fcf",
                ].iloc[0]
            )
            end_fcf = float(
                annual.loc[
                    annual["year"] == window[-1],
                    "fcf",
                ].iloc[0]
            )

            if start_fcf > 0 and end_fcf > 0:
                value = ((end_fcf / start_fcf) ** (1 / 4) - 1) * 100
                break

        records.append(
            {
                "company_id": company_id,
                "fcf_cagr_5yr": value,
            }
        )

    fcf_df = pd.DataFrame(records)

    result = df.drop(
        columns=["fcf_cagr_5yr"],
        errors="ignore",
    ).merge(
        fcf_df,
        on="company_id",
        how="left",
    )

    return result


# ---------------------------------------------------------------------
# Cluster profiling
# ---------------------------------------------------------------------


def load_cluster_labels() -> pd.DataFrame:
    """Load and validate Day-36 cluster labels."""
    if not CLUSTER_LABELS_PATH.exists():
        raise FileNotFoundError(f"Day-36 output not found: {CLUSTER_LABELS_PATH}")

    labels = pd.read_csv(CLUSTER_LABELS_PATH)

    required = [
        "company_id",
        "cluster_id",
        "cluster_name",
        "distance_from_centroid",
    ]

    missing = [column for column in required if column not in labels.columns]

    if missing:
        raise ValueError(f"cluster_labels.csv is missing columns: {missing}")

    labels["cluster_id"] = pd.to_numeric(
        labels["cluster_id"],
        errors="coerce",
    )

    if labels["cluster_id"].isna().any():
        raise ValueError("cluster_labels.csv contains invalid cluster_id values.")

    labels["cluster_id"] = labels["cluster_id"].astype(int)

    if not labels["cluster_id"].between(0, 4).all():
        raise ValueError("cluster_id must be between 0 and 4.")

    _validate_92_companies(
        labels,
        "Cluster labels",
    )

    if len(labels) != EXPECTED_COMPANIES:
        raise ValueError(
            f"cluster_labels.csv must contain exactly 92 rows; found {len(labels)}."
        )

    return labels


def generate_cluster_profiles(
    latest: pd.DataFrame,
    labels: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compute mean and median of all five clustering features per cluster.
    """
    data = latest.merge(
        labels[
            [
                "company_id",
                "cluster_id",
                "cluster_name",
            ]
        ],
        on="company_id",
        how="inner",
    )

    if len(data) != EXPECTED_COMPANIES:
        raise ValueError("Cluster profiling merge did not retain all 92 companies.")

    data = _numeric_columns(
        data,
        CLUSTER_FEATURES,
    )

    records = []

    for cluster_id in range(5):
        group = data[data["cluster_id"] == cluster_id]

        if group.empty:
            raise ValueError(f"Cluster {cluster_id} contains no companies.")

        cluster_name = group["cluster_name"].dropna()

        name = (
            cluster_name.iloc[0] if not cluster_name.empty else f"Cluster {cluster_id}"
        )

        record = {
            "cluster_id": cluster_id,
            "cluster_name": name,
            "company_count": len(group),
        }

        for feature in CLUSTER_FEATURES:
            record[f"{feature}_mean"] = group[feature].mean()
            record[f"{feature}_median"] = group[feature].median()

        records.append(record)

    return pd.DataFrame(records)


# ---------------------------------------------------------------------
# Correlation heatmap
# ---------------------------------------------------------------------


def generate_correlation_heatmap(
    latest: pd.DataFrame,
) -> pd.DataFrame:
    """Generate annotated Pearson correlation heatmap for 10 core KPIs."""
    data = latest[
        [
            "company_id",
            *CORE_KPIS,
        ]
    ].copy()

    data = _numeric_columns(
        data,
        CORE_KPIS,
    )

    correlation = data[CORE_KPIS].corr(method="pearson")

    if correlation.empty:
        raise ValueError("Correlation matrix could not be calculated.")

    plt.figure(figsize=(14, 11))

    sns.heatmap(
        correlation,
        annot=True,
        fmt=".2f",
        cmap="coolwarm",
        center=0,
        linewidths=0.5,
        square=True,
        cbar_kws={"label": "Pearson Correlation"},
    )

    plt.title("Pearson Correlation Matrix — 10 Core KPIs")
    plt.xticks(
        rotation=45,
        ha="right",
    )
    plt.yticks(rotation=0)
    plt.tight_layout()

    plt.savefig(
        CORRELATION_HEATMAP_PATH,
        dpi=150,
        bbox_inches="tight",
    )

    plt.close()

    return correlation


# ---------------------------------------------------------------------
# Outlier detection
# ---------------------------------------------------------------------


def generate_outlier_report(
    latest: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate sector-level Z-scores for the 10 core KPIs.

    A company/metric is flagged when:
        abs(Z-score) > 3

    If a sector has fewer than two usable observations or zero standard
    deviation, that metric is not eligible for a Z-score.
    """
    data = latest[
        [
            "company_id",
            "company_name",
            "broad_sector",
            *CORE_KPIS,
        ]
    ].copy()

    data = _numeric_columns(
        data,
        CORE_KPIS,
    )

    records: list[dict[str, object]] = []

    for metric in CORE_KPIS:
        for sector, group in data.groupby(
            "broad_sector",
            dropna=False,
        ):
            values = group[metric]

            sector_mean = values.mean()
            sector_std = values.std(ddof=0)

            if pd.isna(sector_mean) or pd.isna(sector_std) or sector_std == 0:
                continue

            z_scores = (values - sector_mean) / sector_std

            flagged = group[z_scores.abs() > Z_THRESHOLD]

            for index in flagged.index:
                records.append(
                    {
                        "company_id": data.loc[
                            index,
                            "company_id",
                        ],
                        "company_name": data.loc[
                            index,
                            "company_name",
                        ],
                        "metric": metric,
                        "value": data.loc[
                            index,
                            metric,
                        ],
                        "z_score": z_scores.loc[index],
                        "sector": sector,
                        "sector_mean": sector_mean,
                        "sector_std": sector_std,
                    }
                )

    columns = [
        "company_id",
        "company_name",
        "metric",
        "value",
        "z_score",
        "sector",
        "sector_mean",
        "sector_std",
    ]

    if not records:
        return pd.DataFrame(columns=columns)

    return (
        pd.DataFrame(records)[columns]
        .sort_values(
            ["metric", "sector", "z_score"],
            key=lambda column: column.abs() if column.name == "z_score" else column,
            ascending=False,
        )
        .reset_index(drop=True)
    )


# ---------------------------------------------------------------------
# Portfolio statistics
# ---------------------------------------------------------------------


def generate_portfolio_stats(
    latest: pd.DataFrame,
) -> pd.DataFrame:
    """
    Generate P10/P25/P50/P75/P90/Mean/Std for each core KPI.
    """
    records = []

    for metric in CORE_KPIS:
        values = pd.to_numeric(
            latest[metric],
            errors="coerce",
        ).dropna()

        if values.empty:
            records.append(
                {
                    "Metric": metric,
                    "P10": np.nan,
                    "P25": np.nan,
                    "P50": np.nan,
                    "P75": np.nan,
                    "P90": np.nan,
                    "Mean": np.nan,
                    "Std": np.nan,
                }
            )
            continue

        records.append(
            {
                "Metric": metric,
                "P10": values.quantile(0.10),
                "P25": values.quantile(0.25),
                "P50": values.quantile(0.50),
                "P75": values.quantile(0.75),
                "P90": values.quantile(0.90),
                "Mean": values.mean(),
                "Std": values.std(ddof=1),
            }
        )

    return pd.DataFrame(records)


# ---------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------


def validate_outputs(
    latest: pd.DataFrame,
    profiles: pd.DataFrame,
    correlation: pd.DataFrame,
    outliers: pd.DataFrame,
    portfolio_stats: pd.DataFrame,
) -> None:
    """Run Day-37 output validations."""
    _validate_92_companies(
        latest,
        "Latest KPI dataset",
    )

    if len(profiles) != 5:
        raise ValueError(f"Expected 5 cluster profiles, found {len(profiles)}.")

    if set(profiles["cluster_id"].tolist()) != {0, 1, 2, 3, 4}:
        raise ValueError("Cluster profiles must contain cluster IDs 0–4.")

    if correlation.shape != (
        10,
        10,
    ):
        raise ValueError(
            f"Correlation matrix must be 10 x 10; found {correlation.shape}."
        )

    if len(portfolio_stats) != 10:
        raise ValueError("Portfolio statistics must contain exactly 10 KPIs.")

    expected_metrics = set(CORE_KPIS)

    actual_metrics = set(portfolio_stats["Metric"])

    if actual_metrics != expected_metrics:
        raise ValueError("Portfolio statistics KPI set does not match CORE_KPIS.")

    if outliers.empty:
        print("Outlier validation: no |Z| > 3 observations found.")
    else:
        print(f"Outlier validation: {len(outliers)} flagged company/metric rows.")


# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------


def main() -> None:
    """Run the complete Day-37 profiling and statistics pipeline."""
    print("=" * 70)
    print("DAY 37 — CLUSTER PROFILING & STATISTICS")
    print("=" * 70)

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )
    REPORTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("\n[1/6] Loading latest KPI data...")
    latest = load_latest_kpis()
    print(f"Companies loaded: {len(latest)}")
    print(f"Latest years: {sorted(latest['latest_year'].dropna().unique().tolist())}")

    print("\n[2/6] Loading Day-36 cluster labels...")
    labels = load_cluster_labels()

    print("Cluster counts:")
    print(
        labels.groupby(["cluster_id", "cluster_name"])
        .size()
        .reset_index(name="company_count")
        .to_string(index=False)
    )

    print("\n[3/6] Profiling clusters...")
    profiles = generate_cluster_profiles(
        latest,
        labels,
    )

    profiles.to_csv(
        CLUSTER_PROFILE_PATH,
        index=False,
    )

    print(f"Cluster profiles saved to:\n{CLUSTER_PROFILE_PATH}")
    print(profiles.to_string(index=False))

    print("\n[4/6] Generating Pearson correlation heatmap...")
    correlation = generate_correlation_heatmap(latest)

    print(f"Correlation heatmap saved to:\n{CORRELATION_HEATMAP_PATH}")

    print("\n[5/6] Detecting sector-level outliers...")
    outliers = generate_outlier_report(latest)

    outliers.to_csv(
        OUTLIER_PATH,
        index=False,
    )

    print(f"Outlier report saved to:\n{OUTLIER_PATH}")

    if outliers.empty:
        print("No company/metric observations exceeded |Z| > 3.")
    else:
        print(f"Flagged observations: {len(outliers)}")

    print("\n[6/6] Generating portfolio statistics...")
    portfolio_stats = generate_portfolio_stats(latest)

    portfolio_stats.to_csv(
        PORTFOLIO_STATS_PATH,
        index=False,
    )

    print(f"Portfolio statistics saved to:\n{PORTFOLIO_STATS_PATH}")
    print(portfolio_stats.to_string(index=False))

    print("\nValidating Day-37 outputs...")

    validate_outputs(
        latest,
        profiles,
        correlation,
        outliers,
        portfolio_stats,
    )

    print("\n" + "=" * 70)
    print("DAY 37 COMPLETED SUCCESSFULLY")
    print("=" * 70)

    print("\nGenerated files:")
    print(f"  - {CLUSTER_PROFILE_PATH}")
    print(f"  - {CORRELATION_HEATMAP_PATH}")
    print(f"  - {OUTLIER_PATH}")
    print(f"  - {PORTFOLIO_STATS_PATH}")


if __name__ == "__main__":
    main()
