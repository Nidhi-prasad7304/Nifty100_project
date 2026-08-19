"""
Peer Percentile Ranking Engine
Sprint 3 - Day 18

Calculates percentile rankings for 10 financial metrics
within each of the 11 peer groups.

D/E is inverse-ranked:
    lower D/E = higher percentile

Output table:
    peer_percentiles
"""

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

# -------------------------------------------------------------------
# Paths
# -------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "data" / "db" / "nifty100.db"
PEER_GROUPS_PATH = BASE_DIR / "data" / "raw" / "peer_groups.xlsx"


# -------------------------------------------------------------------
# Configuration
# -------------------------------------------------------------------

METRICS = {
    "ROE": "return_on_equity_pct",
    "ROCE": "return_on_capital_employed_pct",
    "Net Profit Margin": "net_profit_margin_pct",
    "D/E": "debt_to_equity",
    "FCF": "free_cash_flow_cr",
    "PAT CAGR 5yr": "pat_cagr_5yr",
    "Revenue CAGR 5yr": "revenue_cagr_5yr",
    "EPS CAGR 5yr": "eps_cagr_5yr",
    "Interest Coverage": "interest_coverage",
    "Asset Turnover": "asset_turnover",
}


# -------------------------------------------------------------------
# Database
# -------------------------------------------------------------------


def get_connection():
    """Return SQLite database connection."""
    return sqlite3.connect(DB_PATH)


# -------------------------------------------------------------------
# Peer Group Loader
# -------------------------------------------------------------------


def load_peer_groups() -> pd.DataFrame:
    """
    Load peer-group assignments from peer_groups.xlsx.

    Expected logical columns:
        company_id
        peer_group_name

    Column names are normalized to lowercase.
    """

    if not PEER_GROUPS_PATH.exists():
        raise FileNotFoundError(f"Peer groups file not found: {PEER_GROUPS_PATH}")

    excel = pd.ExcelFile(PEER_GROUPS_PATH)

    frames = []

    for sheet in excel.sheet_names:
        df = pd.read_excel(PEER_GROUPS_PATH, sheet_name=sheet)

        if df.empty:
            continue

        df.columns = [str(col).strip().lower().replace(" ", "_") for col in df.columns]

        frames.append(df)

    if not frames:
        raise ValueError("peer_groups.xlsx contains no usable data.")

    peers = pd.concat(frames, ignore_index=True)

    # ---------------------------------------------------------------
    # Normalize possible column names
    # ---------------------------------------------------------------

    company_candidates = [
        "company_id",
        "ticker",
        "symbol",
        "company",
    ]

    peer_candidates = [
        "peer_group_name",
        "peer_group",
        "peer_group_name_",
        "group",
    ]

    company_col = next(
        (col for col in company_candidates if col in peers.columns), None
    )

    peer_col = next((col for col in peer_candidates if col in peers.columns), None)

    if company_col is None:
        raise ValueError(
            "Could not identify company ID column in peer_groups.xlsx. "
            f"Available columns: {list(peers.columns)}"
        )

    if peer_col is None:
        raise ValueError(
            "Could not identify peer group column in peer_groups.xlsx. "
            f"Available columns: {list(peers.columns)}"
        )

    peers = peers.rename(
        columns={
            company_col: "company_id",
            peer_col: "peer_group_name",
        }
    )

    peers["company_id"] = peers["company_id"].astype(str).str.strip().str.upper()

    peers["peer_group_name"] = peers["peer_group_name"].astype(str).str.strip()

    # Remove invalid assignments
    peers.loc[
        peers["peer_group_name"].isin(["", "NAN", "NONE", "NULL"]), "peer_group_name"
    ] = np.nan

    peers = peers[["company_id", "peer_group_name"]].drop_duplicates()

    return peers


# -------------------------------------------------------------------
# Financial Data Loader
# -------------------------------------------------------------------


def load_financial_data(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    Load latest financial metrics for each company.

    Uses the latest available year in financial_ratios.
    """

    query = """
        WITH ranked AS (
            SELECT
                fr.*,
                ROW_NUMBER() OVER (
                    PARTITION BY fr.company_id
                    ORDER BY
                        CAST(
                            substr(fr.year, -4)
                            AS INTEGER
                        ) DESC
                ) AS rn
            FROM financial_ratios fr
        )
        SELECT *
        FROM ranked
        WHERE rn = 1
    """

    df = pd.read_sql_query(query, conn)

    return df


# -------------------------------------------------------------------
# Column Resolution
# -------------------------------------------------------------------


def resolve_metric_columns(df: pd.DataFrame) -> dict:
    """
    Resolve configured metric names against actual DB columns.

    Allows common aliases so the engine remains compatible with
    the project's existing ratio-engine naming.
    """

    aliases = {
        "return_on_equity_pct": [
            "return_on_equity_pct",
            "roe_percentage",
            "roe",
            "return_on_equity",
        ],
        "return_on_capital_employed_pct": [
            "return_on_capital_employed_pct",
            "roce_percentage",
            "roce",
            "return_on_capital_employed",
        ],
        "net_profit_margin_pct": [
            "net_profit_margin_pct",
            "net_profit_margin",
            "npm",
        ],
        "debt_to_equity": [
            "debt_to_equity",
            "debt_equity",
            "de_ratio",
        ],
        "free_cash_flow_cr": [
            "free_cash_flow_cr",
            "free_cash_flow",
            "fcf",
        ],
        "pat_cagr_5yr": [
            "pat_cagr_5yr",
            "pat_cagr_5",
            "profit_cagr_5yr",
        ],
        "revenue_cagr_5yr": [
            "revenue_cagr_5yr",
            "revenue_cagr_5",
            "sales_cagr_5yr",
        ],
        "eps_cagr_5yr": [
            "eps_cagr_5yr",
            "eps_cagr_5",
        ],
        "interest_coverage": [
            "interest_coverage",
            "interest_coverage_ratio",
            "icr",
        ],
        "asset_turnover": [
            "asset_turnover",
            "asset_turnover_ratio",
        ],
    }

    resolved = {}

    available = {str(col).lower(): col for col in df.columns}

    for metric_name, configured_column in METRICS.items():
        candidates = aliases.get(configured_column, [configured_column])

        found = None

        for candidate in candidates:
            if candidate.lower() in available:
                found = available[candidate.lower()]
                break

        if found is not None:
            resolved[metric_name] = found
        else:
            print(f"WARNING: Column not found for {metric_name}: {candidates}")

    return resolved


# -------------------------------------------------------------------
# Percentile Calculation
# -------------------------------------------------------------------


def calculate_percentile(series: pd.Series) -> pd.Series:
    """
    Calculate percentile rank.

    Equivalent conceptually to SQL/PERCENT_RANK:

        (rank - 1) / (n - 1)

    For a single observation, percentile = 1.0.
    """

    clean = pd.to_numeric(series, errors="coerce")

    valid_count = clean.notna().sum()

    if valid_count == 0:
        return pd.Series(np.nan, index=series.index, dtype=float)

    if valid_count == 1:
        result = pd.Series(np.nan, index=series.index, dtype=float)

        result.loc[clean.notna()] = 1.0

        return result

    ranks = clean.rank(method="min", ascending=True)

    percentile = (ranks - 1) / (valid_count - 1)

    return percentile


# -------------------------------------------------------------------
# Peer Ranking Engine
# -------------------------------------------------------------------


def calculate_peer_percentiles(
    financial_df: pd.DataFrame,
    peer_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate percentile rankings for all configured metrics.

    Ranking is performed separately inside each peer group.
    """

    if "company_id" not in financial_df.columns:
        raise ValueError("financial_ratios does not contain company_id.")

    financial_df = financial_df.copy()

    financial_df["company_id"] = (
        financial_df["company_id"].astype(str).str.strip().str.upper()
    )

    # ---------------------------------------------------------------
    # Attach peer groups
    # ---------------------------------------------------------------

    merged = financial_df.merge(
        peer_df,
        on="company_id",
        how="left",
    )

    # ---------------------------------------------------------------
    # Resolve metric columns
    # ---------------------------------------------------------------

    resolved_metrics = resolve_metric_columns(merged)

    output_rows = []

    # ---------------------------------------------------------------
    # Process only companies with peer groups
    # ---------------------------------------------------------------

    assigned = merged[
        merged["peer_group_name"].notna()
        & (merged["peer_group_name"].astype(str).str.strip() != "")
    ].copy()

    if assigned.empty:
        print("No peer group assigned")
        return pd.DataFrame(
            columns=[
                "company_id",
                "peer_group_name",
                "metric",
                "value",
                "percentile_rank",
                "year",
            ]
        )

    # ---------------------------------------------------------------
    # Calculate metric-by-metric within each peer group
    # ---------------------------------------------------------------

    for metric_name, column_name in resolved_metrics.items():
        for peer_group, group in assigned.groupby("peer_group_name", dropna=True):
            values = pd.to_numeric(group[column_name], errors="coerce")

            percentile = calculate_percentile(values)

            # D/E: lower is better
            if metric_name == "D/E":
                percentile = 1.0 - percentile

            for idx in group.index:
                value = values.loc[idx]
                rank = percentile.loc[idx]

                if pd.isna(value):
                    continue

                output_rows.append(
                    {
                        "company_id": group.loc[idx, "company_id"],
                        "peer_group_name": peer_group,
                        "metric": metric_name,
                        "value": float(value),
                        "percentile_rank": (float(rank) if not pd.isna(rank) else None),
                        "year": group.loc[idx, "year"],
                    }
                )

    result = pd.DataFrame(
        output_rows,
        columns=[
            "company_id",
            "peer_group_name",
            "metric",
            "value",
            "percentile_rank",
            "year",
        ],
    )

    return result


# -------------------------------------------------------------------
# Database Table
# -------------------------------------------------------------------


def create_peer_percentiles_table(
    conn: sqlite3.Connection,
) -> None:
    """Create peer_percentiles table if it does not exist."""

    conn.execute("""
        CREATE TABLE IF NOT EXISTS peer_percentiles (
            company_id TEXT NOT NULL,
            peer_group_name TEXT NOT NULL,
            metric TEXT NOT NULL,
            value REAL,
            percentile_rank REAL,
            year TEXT,
            UNIQUE (
                company_id,
                peer_group_name,
                metric,
                year
            )
        )
        """)

    conn.commit()


# -------------------------------------------------------------------
# Database Writer
# -------------------------------------------------------------------


def save_peer_percentiles(
    conn: sqlite3.Connection,
    df: pd.DataFrame,
) -> None:
    """Replace current peer percentile results."""

    create_peer_percentiles_table(conn)

    # Day 18 is a full rebuild of the derived table.
    conn.execute("DELETE FROM peer_percentiles")

    if not df.empty:
        df.to_sql(
            "peer_percentiles",
            conn,
            if_exists="append",
            index=False,
        )

    conn.commit()


# -------------------------------------------------------------------
# Validation
# -------------------------------------------------------------------


def validate_output(
    conn: sqlite3.Connection,
) -> None:
    """Print basic Day 18 validation information."""

    count = conn.execute("""
        SELECT COUNT(*)
        FROM peer_percentiles
        """).fetchone()[0]

    companies = conn.execute("""
        SELECT COUNT(DISTINCT company_id)
        FROM peer_percentiles
        """).fetchone()[0]

    groups = conn.execute("""
        SELECT COUNT(DISTINCT peer_group_name)
        FROM peer_percentiles
        """).fetchone()[0]

    metrics = conn.execute("""
        SELECT COUNT(DISTINCT metric)
        FROM peer_percentiles
        """).fetchone()[0]

    print()
    print("========== DAY 18 VALIDATION ==========")
    print(f"peer_percentiles rows : {count}")
    print(f"companies ranked      : {companies}")
    print(f"peer groups           : {groups}")
    print(f"metrics ranked        : {metrics}")

    print()
    print("Metric counts:")

    rows = conn.execute("""
        SELECT metric, COUNT(*)
        FROM peer_percentiles
        GROUP BY metric
        ORDER BY metric
        """).fetchall()

    for metric, metric_count in rows:
        print(f"  {metric:<25} {metric_count}")

    # Check percentile boundaries
    invalid = conn.execute("""
        SELECT COUNT(*)
        FROM peer_percentiles
        WHERE percentile_rank < 0
           OR percentile_rank > 1
        """).fetchone()[0]

    print()
    print(f"Invalid percentile ranks : {invalid}")

    if invalid == 0:
        print("PASS: All percentile ranks are between 0 and 1.")
    else:
        print("FAIL: Invalid percentile ranks detected.")


# -------------------------------------------------------------------
# Main
# -------------------------------------------------------------------


def main():
    print("Starting Day 18 peer percentile ranking...")

    print(f"Database: {DB_PATH}")
    print(f"Peer groups: {PEER_GROUPS_PATH}")

    # ---------------------------------------------------------------
    # Database
    # ---------------------------------------------------------------

    conn = get_connection()

    try:
        # -----------------------------------------------------------
        # Load peer groups
        # -----------------------------------------------------------

        print()
        print("========== PEER GROUP LOAD ==========")

        peer_df = load_peer_groups()

        print(f"Peer assignments loaded : {len(peer_df)}")

        print(f"Peer groups found       : {peer_df['peer_group_name'].nunique()}")

        # -----------------------------------------------------------
        # Load financial data
        # -----------------------------------------------------------

        print()
        print("========== FINANCIAL DATA LOAD ==========")

        financial_df = load_financial_data(conn)

        print(f"Financial rows loaded : {len(financial_df)}")

        # -----------------------------------------------------------
        # Calculate
        # -----------------------------------------------------------

        print()
        print("========== PERCENTILE CALCULATION ==========")

        result = calculate_peer_percentiles(
            financial_df,
            peer_df,
        )

        print(f"Percentile rows generated : {len(result)}")

        # -----------------------------------------------------------
        # Save
        # -----------------------------------------------------------

        print()
        print("========== DATABASE WRITE ==========")

        save_peer_percentiles(
            conn,
            result,
        )

        print("peer_percentiles table populated.")

        # -----------------------------------------------------------
        # Validation
        # -----------------------------------------------------------

        validate_output(conn)

    finally:
        conn.close()

    print()
    print("Day 18 peer percentile ranking completed.")


if __name__ == "__main__":
    main()
