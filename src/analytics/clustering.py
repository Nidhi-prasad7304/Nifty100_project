"""
Day 36 — KMeans Clustering

Clusters all 92 companies into 5 financial archetypes using:
    - return_on_equity_pct
    - debt_to_equity
    - revenue_cagr_5yr
    - fcf_cagr_5yr
    - operating_profit_margin_pct

Pipeline:
    1. Load the complete company universe from SQLite.
    2. Load latest available financial-ratio values.
    3. Calculate 5-year FCF CAGR from cashflow_kpis.
    4. Recover sector from financial_ratios / sectors where available.
    5. Preserve all companies, including companies with missing ratios.
    6. Impute missing features using sector median.
    7. Standardize features using StandardScaler.
    8. Generate elbow plot for k=2..10.
    9. Run KMeans with 5 clusters, random_state=42.
   10. Calculate distance from assigned centroid.
   11. Assign provisional descriptive cluster names.
   12. Export output/cluster_labels.csv.

Day 37 should review cluster profiles and refine the provisional names.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DB_PATH = PROJECT_ROOT / "data" / "db" / "nifty100.db"
REPORTS_DIR = PROJECT_ROOT / "reports"
OUTPUT_DIR = PROJECT_ROOT / "output"

ELBOW_PATH = REPORTS_DIR / "elbow_plot.png"
CLUSTER_OUTPUT_PATH = OUTPUT_DIR / "cluster_labels.csv"


# ---------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------

FEATURES = [
    "return_on_equity_pct",
    "debt_to_equity",
    "revenue_cagr_5yr",
    "fcf_cagr_5yr",
    "operating_profit_margin_pct",
]

N_EXPECTED_COMPANIES = 92
N_CLUSTERS = 5
RANDOM_STATE = 42


# ---------------------------------------------------------------------
# FCF CAGR
# ---------------------------------------------------------------------


def _calculate_fcf_cagr(company_df: pd.DataFrame) -> float:
    """
    Calculate 5-year FCF CAGR using the latest five consecutive years.

    CAGR:
        (Ending FCF / Starting FCF) ** (1 / 4) - 1

    Returns percentage CAGR.

    If the starting or ending FCF is non-positive, CAGR is treated as
    unavailable and will later be handled by sector-median imputation.
    """

    data = company_df.copy()

    data["year"] = pd.to_numeric(
        data["year"],
        errors="coerce",
    )

    data["fcf"] = pd.to_numeric(
        data["fcf"],
        errors="coerce",
    )

    data = data.dropna(subset=["year", "fcf"]).sort_values("year")

    if data.empty:
        return np.nan

    # Remove duplicate company/year rows using the median FCF.
    data = data.groupby("year", as_index=False)["fcf"].median().sort_values("year")

    years = data["year"].astype(int).tolist()

    latest_five = None

    for end_index in range(len(years) - 1, 3, -1):
        candidate_years = years[end_index - 4 : end_index + 1]

        if all(candidate_years[i] + 1 == candidate_years[i + 1] for i in range(4)):
            latest_five = data.iloc[end_index - 4 : end_index + 1]
            break

    if latest_five is None:
        return np.nan

    start_fcf = float(latest_five.iloc[0]["fcf"])
    end_fcf = float(latest_five.iloc[-1]["fcf"])

    if start_fcf <= 0 or end_fcf <= 0:
        return np.nan

    return ((end_fcf / start_fcf) ** (1 / 4) - 1) * 100


# ---------------------------------------------------------------------
# Sector lookup
# ---------------------------------------------------------------------


def _load_sector_lookup(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    Load company-sector mapping.

    Primary source:
        financial_ratios.broad_sector

    Fallback source:
        sectors table, if it contains a company_id and sector-like
        column.

    The function is deliberately schema-aware because the companies
    table does not contain broad_sector in this project database.
    """

    # First use the existing financial_ratios sector information.
    ratio_sector = pd.read_sql_query(
        """
        SELECT
            company_id,
            broad_sector
        FROM financial_ratios
        WHERE broad_sector IS NOT NULL
          AND TRIM(broad_sector) <> ''
        """,
        conn,
    )

    if not ratio_sector.empty:
        ratio_sector = ratio_sector.drop_duplicates(subset=["company_id"])[
            ["company_id", "broad_sector"]
        ]

    # Try sectors table only if necessary.
    missing_sector_ids = set()

    if ratio_sector.empty:
        missing_sector_ids = set()
    else:
        company_ids = set(
            pd.read_sql_query(
                "SELECT id FROM companies",
                conn,
            )["id"]
        )
        known_ids = set(ratio_sector["company_id"])
        missing_sector_ids = company_ids - known_ids

    try:
        sector_columns = pd.read_sql_query(
            "PRAGMA table_info(sectors)",
            conn,
        )

        column_names = sector_columns["name"].tolist()

        if "company_id" in column_names:
            sector_candidates = [
                c
                for c in column_names
                if c.lower()
                in {
                    "broad_sector",
                    "sector",
                    "sector_name",
                    "industry",
                    "sector_id",
                }
            ]

            if sector_candidates:
                sector_column = sector_candidates[0]

                sectors = pd.read_sql_query(
                    f"""
                    SELECT
                        company_id,
                        "{sector_column}" AS broad_sector
                    FROM sectors
                    WHERE "{sector_column}" IS NOT NULL
                    """,
                    conn,
                )

                sectors = sectors[sectors["company_id"].isin(missing_sector_ids)]

                if not sectors.empty:
                    if ratio_sector.empty:
                        ratio_sector = sectors.copy()
                    else:
                        ratio_sector = pd.concat(
                            [ratio_sector, sectors],
                            ignore_index=True,
                        )

                    ratio_sector = ratio_sector.drop_duplicates(
                        subset=["company_id"],
                        keep="first",
                    )

    except (sqlite3.DatabaseError, pd.errors.DatabaseError) as exc:
        # Sector lookup must never prevent the complete company universe
        # from reaching the imputation stage.
        logger.warning(
            "Optional sectors-table lookup failed; continuing with "
            "available sector mappings: %s",
            exc,
        )

    return ratio_sector


# ---------------------------------------------------------------------
# Database loading
# ---------------------------------------------------------------------


def load_clustering_data() -> pd.DataFrame:
    """
    Load exactly one clustering row per company.

    IMPORTANT:
        The companies table is the master universe. A LEFT JOIN is used
        so a company such as SBIN is not silently dropped just because
        it currently has no financial_ratios row.

    Missing feature values are intentionally retained as NaN and are
    handled by sector-median imputation later.
    """

    conn = sqlite3.connect(DB_PATH)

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
        SELECT
            company_id,
            broad_sector,
            year,
            return_on_equity_pct,
            debt_to_equity,
            revenue_cagr_5yr,
            operating_profit_margin_pct
        FROM financial_ratios
        """,
        conn,
    )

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

    sector_lookup = _load_sector_lookup(conn)

    conn.close()

    if companies.empty:
        raise ValueError("No companies found in companies table.")

    # -------------------------------------------------------------
    # Normalize ratios
    # -------------------------------------------------------------

    if not ratios.empty:
        ratios["year_num"] = pd.to_numeric(
            ratios["year"],
            errors="coerce",
        )

        ratios = ratios.dropna(subset=["company_id", "year_num"]).copy()

        ratios["year_num"] = ratios["year_num"].astype(int)

        numeric_ratio_columns = [
            "return_on_equity_pct",
            "debt_to_equity",
            "revenue_cagr_5yr",
            "operating_profit_margin_pct",
        ]

        for column in numeric_ratio_columns:
            ratios[column] = pd.to_numeric(
                ratios[column],
                errors="coerce",
            )

        # Latest year for each company.
        latest_year = (
            ratios.groupby("company_id")["year_num"]
            .max()
            .reset_index()
            .rename(columns={"year_num": "latest_year"})
        )

        ratios = ratios.merge(
            latest_year,
            on="company_id",
            how="inner",
        )

        ratios = ratios[ratios["year_num"] == ratios["latest_year"]].copy()

        # Collapse duplicate latest-year rows.
        ratios = ratios.groupby(
            "company_id",
            as_index=False,
        ).agg(
            broad_sector=(
                "broad_sector",
                "first",
            ),
            return_on_equity_pct=(
                "return_on_equity_pct",
                "median",
            ),
            debt_to_equity=(
                "debt_to_equity",
                "median",
            ),
            revenue_cagr_5yr=(
                "revenue_cagr_5yr",
                "median",
            ),
            operating_profit_margin_pct=(
                "operating_profit_margin_pct",
                "median",
            ),
        )
    else:
        ratios = pd.DataFrame(
            columns=[
                "company_id",
                "broad_sector",
                "return_on_equity_pct",
                "debt_to_equity",
                "revenue_cagr_5yr",
                "operating_profit_margin_pct",
            ]
        )

    # -------------------------------------------------------------
    # FCF CAGR
    # -------------------------------------------------------------

    fcf_cagr_records = []

    if not cashflow.empty:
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
            fcf_cagr_records.append(
                {
                    "company_id": company_id,
                    "fcf_cagr_5yr": _calculate_fcf_cagr(company_df),
                }
            )

    fcf_cagr_df = pd.DataFrame(
        fcf_cagr_records,
        columns=[
            "company_id",
            "fcf_cagr_5yr",
        ],
    )

    # -------------------------------------------------------------
    # Start from complete 92-company master universe.
    # -------------------------------------------------------------

    df = companies.merge(
        ratios,
        on="company_id",
        how="left",
    )

    df = df.merge(
        sector_lookup,
        on="company_id",
        how="left",
        suffixes=("", "_lookup"),
    )

    # Prefer the sector already stored in financial_ratios.
    if "broad_sector_lookup" in df.columns:
        df["broad_sector"] = df["broad_sector"].fillna(df["broad_sector_lookup"])
        df = df.drop(columns=["broad_sector_lookup"])

    df = df.merge(
        fcf_cagr_df,
        on="company_id",
        how="left",
    )

    # -------------------------------------------------------------
    # Validate master-company coverage.
    # -------------------------------------------------------------

    unique_companies = df["company_id"].nunique()

    print(f"Unique companies in clustering dataset: {unique_companies}")

    if unique_companies != N_EXPECTED_COMPANIES:
        raise ValueError(
            f"Day 36 requires {N_EXPECTED_COMPANIES} unique companies, "
            f"but {unique_companies} were found."
        )

    if len(df) != N_EXPECTED_COMPANIES:
        raise ValueError(
            f"Expected exactly {N_EXPECTED_COMPANIES} clustering rows, "
            f"but found {len(df)}."
        )

    # -------------------------------------------------------------
    # Required output columns.
    # -------------------------------------------------------------

    df = df[
        [
            "company_id",
            "company_name",
            "broad_sector",
            "return_on_equity_pct",
            "debt_to_equity",
            "revenue_cagr_5yr",
            "fcf_cagr_5yr",
            "operating_profit_margin_pct",
        ]
    ].copy()

    return df.sort_values("company_id").reset_index(drop=True)


# ---------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------


def validate_input_data(df: pd.DataFrame) -> None:
    """Validate clustering dataset structure."""

    required_columns = [
        "company_id",
        "company_name",
        "broad_sector",
        *FEATURES,
    ]

    missing = [column for column in required_columns if column not in df.columns]

    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    if df["company_id"].duplicated().any():
        duplicates = df.loc[
            df["company_id"].duplicated(keep=False),
            "company_id",
        ].unique()

        raise ValueError(f"Duplicate company rows found: {duplicates.tolist()}")


# ---------------------------------------------------------------------
# Sector Median Imputation
# ---------------------------------------------------------------------


def impute_sector_median(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Fill missing clustering features using sector median.

    If a company's sector is unavailable, the global feature median is
    used as a final fallback. This prevents a missing sector label from
    causing the entire company to be dropped.

    The company itself is never removed because of missing KPI values.
    """

    result = df.copy()

    # Clean sector labels.
    result["broad_sector"] = result["broad_sector"].astype("string").str.strip()

    missing_sector = result["broad_sector"].isna() | (result["broad_sector"] == "")

    if missing_sector.any():
        print("\nWarning: companies with missing sector:")

        print(
            result.loc[
                missing_sector,
                ["company_id", "company_name"],
            ].to_string(index=False)
        )

        print(
            "\nSector is unavailable for these companies. "
            "Feature-level global median fallback will be used."
        )

    for feature in FEATURES:
        result[feature] = pd.to_numeric(
            result[feature],
            errors="coerce",
        )

        sector_median = result.groupby(
            "broad_sector",
            dropna=False,
        )[
            feature
        ].transform("median")

        result[feature] = result[feature].fillna(sector_median)

        # Final fallback.
        result[feature] = result[feature].fillna(result[feature].median())

    remaining_missing = result[FEATURES].isna().sum()

    if remaining_missing.any():
        raise ValueError(
            f"Missing values remain after imputation:\n{remaining_missing}"
        )

    return result


# ---------------------------------------------------------------------
# Standardisation
# ---------------------------------------------------------------------


def standardize_features(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, StandardScaler]:
    """Standardize features to zero mean and unit variance."""

    scaler = StandardScaler()

    scaled_values = scaler.fit_transform(df[FEATURES])

    scaled_df = pd.DataFrame(
        scaled_values,
        columns=FEATURES,
        index=df.index,
    )

    return scaled_df, scaler


# ---------------------------------------------------------------------
# Elbow Plot
# ---------------------------------------------------------------------


def generate_elbow_plot(
    scaled_features: pd.DataFrame,
) -> tuple[list[int], list[float]]:
    """Generate elbow plot for k=2 through k=10."""

    k_values = list(range(2, 11))
    inertias = []

    for k in k_values:
        model = KMeans(
            n_clusters=k,
            random_state=RANDOM_STATE,
            n_init=10,
        )

        model.fit(scaled_features)
        inertias.append(model.inertia_)

    REPORTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    plt.figure(figsize=(9, 6))

    plt.plot(
        k_values,
        inertias,
        marker="o",
    )

    # Explicitly mark the required k=5 point.
    k5_index = k_values.index(N_CLUSTERS)

    plt.scatter(
        [N_CLUSTERS],
        [inertias[k5_index]],
        s=80,
        zorder=3,
        label="Required k=5",
    )

    plt.xlabel("Number of Clusters (k)")
    plt.ylabel("Inertia")
    plt.title("KMeans Elbow Plot")

    plt.xticks(k_values)
    plt.grid(True, alpha=0.3)
    plt.legend()

    plt.tight_layout()

    plt.savefig(
        ELBOW_PATH,
        dpi=150,
        bbox_inches="tight",
    )

    plt.close()

    return k_values, inertias


# ---------------------------------------------------------------------
# Cluster Names
# ---------------------------------------------------------------------


def assign_cluster_names(
    df: pd.DataFrame,
) -> dict[int, str]:
    """
    Assign provisional financial archetype names.

    Names are based on cluster-level feature profiles and should be
    reviewed on Day 37 using actual company membership and statistics.
    """

    profiles = df.groupby("cluster_id")[FEATURES].mean()

    quality_score = (
        profiles["return_on_equity_pct"].rank(pct=True)
        + profiles["operating_profit_margin_pct"].rank(pct=True)
        + profiles["revenue_cagr_5yr"].rank(pct=True)
        + profiles["fcf_cagr_5yr"].rank(pct=True)
        - profiles["debt_to_equity"].rank(pct=True)
    )

    growth_score = profiles["revenue_cagr_5yr"].rank(pct=True) + profiles[
        "fcf_cagr_5yr"
    ].rank(pct=True)

    names: dict[int, str] = {}
    remaining = set(profiles.index)

    # 1. Strongest overall quality.
    quality_cluster = quality_score.idxmax()

    names[quality_cluster] = "High-Quality Compounders"
    remaining.remove(quality_cluster)

    # 2. Strongest growth among remaining clusters.
    growth_cluster = max(
        remaining,
        key=lambda cluster: growth_score.loc[cluster],
    )

    names[growth_cluster] = "Emerging Growth"
    remaining.remove(growth_cluster)

    # 3. Lowest leverage.
    defensive_cluster = min(
        remaining,
        key=lambda cluster: profiles.loc[
            cluster,
            "debt_to_equity",
        ],
    )

    names[defensive_cluster] = "Defensive Dividend Payers"
    remaining.remove(defensive_cluster)

    # 4. Weakest overall profile.
    weakness_score = (
        profiles["return_on_equity_pct"].rank(pct=True)
        + profiles["operating_profit_margin_pct"].rank(pct=True)
        + profiles["revenue_cagr_5yr"].rank(pct=True)
        + profiles["fcf_cagr_5yr"].rank(pct=True)
    )

    distressed_cluster = min(
        remaining,
        key=lambda cluster: weakness_score.loc[cluster],
    )

    names[distressed_cluster] = "Distressed or Turnaround"
    remaining.remove(distressed_cluster)

    # 5. Remaining cluster.
    for cluster in remaining:
        names[cluster] = "Value Cyclicals"

    return names


# ---------------------------------------------------------------------
# Main Clustering
# ---------------------------------------------------------------------


def run_clustering() -> pd.DataFrame:
    """Run the complete Day 36 clustering pipeline."""

    print("=" * 70)
    print("DAY 36 — KMEANS CLUSTERING")
    print("=" * 70)

    # -------------------------------------------------------------
    # 1. Load
    # -------------------------------------------------------------

    print("\n[1/7] Loading clustering data...")

    df = load_clustering_data()

    print(f"Companies loaded: {len(df)}")

    validate_input_data(df)

    # -------------------------------------------------------------
    # 2. Imputation
    # -------------------------------------------------------------

    print("\n[2/7] Applying sector-median imputation...")

    missing_before = df[FEATURES].isna().sum()

    print("Missing values before imputation:")
    print(missing_before)

    df = impute_sector_median(df)

    missing_after = df[FEATURES].isna().sum()

    print("\nMissing values after imputation:")
    print(missing_after)

    # -------------------------------------------------------------
    # 3. StandardScaler
    # -------------------------------------------------------------

    print("\n[3/7] Standardizing clustering features...")

    scaled_features, _ = standardize_features(df)

    print("Features standardized to zero mean and unit variance.")

    for feature in FEATURES:
        print(f"  - {feature}")

    # -------------------------------------------------------------
    # 4. Elbow
    # -------------------------------------------------------------

    print("\n[4/7] Generating elbow plot...")

    k_values, inertias = generate_elbow_plot(scaled_features)

    for k, inertia in zip(
        k_values,
        inertias,
    ):
        print(f"  k={k}: inertia={inertia:.4f}")

    print(f"\nElbow plot saved to:\n{ELBOW_PATH}")

    print(
        "\nNote: k=5 is the required clustering value. "
        "The elbow plot should be reviewed to confirm whether "
        "the reduction in inertia visibly starts flattening around k=5."
    )

    # -------------------------------------------------------------
    # 5. KMeans
    # -------------------------------------------------------------

    print("\n[5/7] Running KMeans with k=5...")

    model = KMeans(
        n_clusters=N_CLUSTERS,
        random_state=RANDOM_STATE,
        n_init=10,
    )

    cluster_ids = model.fit_predict(scaled_features)

    df["cluster_id"] = cluster_ids

    # -------------------------------------------------------------
    # 6. Distance from centroid
    # -------------------------------------------------------------

    print("\n[6/7] Calculating centroid distances...")

    distances = []

    for index, cluster_id in enumerate(cluster_ids):
        point = scaled_features.iloc[index].to_numpy()

        centroid = model.cluster_centers_[cluster_id]

        distance = float(np.linalg.norm(point - centroid))

        distances.append(distance)

    df["distance_from_centroid"] = distances

    # -------------------------------------------------------------
    # 7. Names
    # -------------------------------------------------------------

    print("\n[7/7] Assigning provisional cluster names...")

    cluster_names = assign_cluster_names(df)

    df["cluster_name"] = df["cluster_id"].map(cluster_names)

    # -------------------------------------------------------------
    # Export
    # -------------------------------------------------------------

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output = df[
        [
            "company_id",
            "cluster_id",
            "cluster_name",
            "distance_from_centroid",
        ]
    ].copy()

    output = output.sort_values(
        [
            "cluster_id",
            "distance_from_centroid",
        ]
    )

    output.to_csv(
        CLUSTER_OUTPUT_PATH,
        index=False,
    )

    # -------------------------------------------------------------
    # Results
    # -------------------------------------------------------------

    print("\n" + "=" * 70)
    print("CLUSTERING RESULTS")
    print("=" * 70)

    print(f"\nTotal companies: {len(output)}")

    print("\nCluster counts:")

    cluster_summary = (
        output.groupby(
            [
                "cluster_id",
                "cluster_name",
            ]
        )
        .size()
        .reset_index(name="company_count")
        .sort_values("cluster_id")
    )

    print(cluster_summary.to_string(index=False))

    print(f"\nCluster labels saved to:\n{CLUSTER_OUTPUT_PATH}")

    print(f"\nElbow plot saved to:\n{ELBOW_PATH}")

    print("\nDay 36 clustering completed successfully.")

    return output


if __name__ == "__main__":
    run_clustering()
