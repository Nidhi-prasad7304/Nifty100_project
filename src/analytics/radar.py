"""
Day 19 — Radar Charts

Generates peer-group radar charts for Nifty 100 companies.

8 axes:
    1. ROE
    2. ROCE
    3. NPM
    4. D/E
    5. FCF Score
    6. PAT CAGR 5yr
    7. Revenue CAGR 5yr
    8. Composite Score

Peer-group companies:
    - Company values are shown as a filled polygon.
    - Peer-group average is shown as a dashed outline.

Companies without a peer group:
    - A standalone chart is generated.
    - Nifty 100 average is used as the reference.

Output:
    reports/radar_charts/<COMPANY_ID>_radar.png
"""

import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# -------------------------------------------------------------------
# Paths
# -------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "data" / "db" / "nifty100.db"
PEER_GROUPS_PATH = BASE_DIR / "data" / "raw" / "peer_groups.xlsx"
OUTPUT_DIR = BASE_DIR / "reports" / "radar_charts"


# -------------------------------------------------------------------
# Radar configuration
# -------------------------------------------------------------------

AXES = [
    "ROE",
    "ROCE",
    "NPM",
    "D/E",
    "FCF Score",
    "PAT CAGR 5yr",
    "Revenue CAGR 5yr",
    "Composite Score",
]

# Metrics that already have percentile scores in peer_percentiles.
PERCENTILE_METRICS = {
    "ROE": "ROE",
    "ROCE": "ROCE",
    "NPM": "Net Profit Margin",
    "D/E": "D/E",
    "FCF Score": "FCF",
    "PAT CAGR 5yr": "PAT CAGR 5yr",
    "Revenue CAGR 5yr": "Revenue CAGR 5yr",
}


# -------------------------------------------------------------------
# Database
# -------------------------------------------------------------------


def get_connection():
    """Create SQLite connection."""
    return sqlite3.connect(DB_PATH)


# -------------------------------------------------------------------
# Peer group loader
# -------------------------------------------------------------------


def load_peer_groups() -> pd.DataFrame:
    """
    Load peer-group assignments from peer_groups.xlsx.

    Supports common column names:
        company_id / ticker / symbol / company
        peer_group_name / peer_group / group
    """

    if not PEER_GROUPS_PATH.exists():
        raise FileNotFoundError(f"Peer groups file not found: {PEER_GROUPS_PATH}")

    excel = pd.ExcelFile(PEER_GROUPS_PATH)

    frames = []

    for sheet in excel.sheet_names:
        df = pd.read_excel(
            PEER_GROUPS_PATH,
            sheet_name=sheet,
        )

        if df.empty:
            continue

        df.columns = [str(col).strip().lower().replace(" ", "_") for col in df.columns]

        frames.append(df)

    if not frames:
        raise ValueError("No usable sheets found in peer_groups.xlsx.")

    peers = pd.concat(
        frames,
        ignore_index=True,
    )

    company_candidates = [
        "company_id",
        "ticker",
        "symbol",
        "company",
    ]

    peer_candidates = [
        "peer_group_name",
        "peer_group",
        "group",
    ]

    company_col = next(
        (col for col in company_candidates if col in peers.columns),
        None,
    )

    peer_col = next(
        (col for col in peer_candidates if col in peers.columns),
        None,
    )

    if company_col is None:
        raise ValueError(
            "Could not find company ID column in peer_groups.xlsx. "
            f"Columns: {list(peers.columns)}"
        )

    if peer_col is None:
        raise ValueError(
            "Could not find peer group column in peer_groups.xlsx. "
            f"Columns: {list(peers.columns)}"
        )

    peers = peers.rename(
        columns={
            company_col: "company_id",
            peer_col: "peer_group_name",
        }
    )

    peers["company_id"] = peers["company_id"].astype(str).str.strip().str.upper()

    peers["peer_group_name"] = peers["peer_group_name"].astype(str).str.strip()

    peers.loc[
        peers["peer_group_name"].isin(["", "NAN", "NONE", "NULL"]),
        "peer_group_name",
    ] = np.nan

    return peers[["company_id", "peer_group_name"]].drop_duplicates()


# -------------------------------------------------------------------
# Financial data
# -------------------------------------------------------------------


def load_latest_financial_data(
    conn: sqlite3.Connection,
) -> pd.DataFrame:
    """
    Load the latest financial_ratios row for each company.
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

    return pd.read_sql_query(
        query,
        conn,
    )


# -------------------------------------------------------------------
# Peer percentile data
# -------------------------------------------------------------------


def load_peer_percentiles(
    conn: sqlite3.Connection,
) -> pd.DataFrame:
    """Load existing Day 18 percentile rankings."""

    query = """
        SELECT
            company_id,
            peer_group_name,
            metric,
            value,
            percentile_rank,
            year
        FROM peer_percentiles
    """

    return pd.read_sql_query(
        query,
        conn,
    )


# -------------------------------------------------------------------
# Composite scores
# -------------------------------------------------------------------


def load_composite_scores(
    financial_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Extract company composite quality scores.

    Composite score was generated during Day 17.
    """

    columns = [
        "company_id",
        "composite_quality_score",
    ]

    missing = [col for col in columns if col not in financial_df.columns]

    if missing:
        raise ValueError(f"Missing required composite score columns: {missing}")

    return financial_df[columns].copy()


# -------------------------------------------------------------------
# Percentile lookup
# -------------------------------------------------------------------


def build_percentile_matrix(
    peer_percentiles: pd.DataFrame,
) -> pd.DataFrame:
    """
    Convert long-form peer_percentiles into one row per company.

    Values are converted from 0–1 to 0–100.
    """

    if peer_percentiles.empty:
        return pd.DataFrame(
            columns=[
                "company_id",
                "peer_group_name",
                *AXES,
            ]
        )

    df = peer_percentiles.copy()

    df["company_id"] = df["company_id"].astype(str).str.strip().str.upper()

    pivot = df.pivot_table(
        index=[
            "company_id",
            "peer_group_name",
        ],
        columns="metric",
        values="percentile_rank",
        aggfunc="first",
    ).reset_index()

    pivot.columns.name = None

    rename_map = {
        "ROE": "ROE",
        "ROCE": "ROCE",
        "Net Profit Margin": "NPM",
        "D/E": "D/E",
        "FCF": "FCF Score",
        "PAT CAGR 5yr": "PAT CAGR 5yr",
        "Revenue CAGR 5yr": "Revenue CAGR 5yr",
    }

    pivot = pivot.rename(columns=rename_map)

    for axis in [
        "ROE",
        "ROCE",
        "NPM",
        "D/E",
        "FCF Score",
        "PAT CAGR 5yr",
        "Revenue CAGR 5yr",
    ]:
        if axis not in pivot.columns:
            pivot[axis] = np.nan

        pivot[axis] = (
            pd.to_numeric(
                pivot[axis],
                errors="coerce",
            )
            * 100
        )

    return pivot[
        [
            "company_id",
            "peer_group_name",
            "ROE",
            "ROCE",
            "NPM",
            "D/E",
            "FCF Score",
            "PAT CAGR 5yr",
            "Revenue CAGR 5yr",
        ]
    ]


# -------------------------------------------------------------------
# Composite score normalization
# -------------------------------------------------------------------


def normalize_composite_score(
    series: pd.Series,
) -> pd.Series:
    """
    Convert composite score to 0–100 radar scale.

    If score is already 0–100, preserve it.

    Otherwise min-max normalize the available scores.
    """

    values = pd.to_numeric(
        series,
        errors="coerce",
    )

    valid = values.dropna()

    if valid.empty:
        return values

    # Day 17 composite score should already be 0–100.
    if valid.min() >= 0 and valid.max() <= 100:
        return values

    min_value = valid.min()
    max_value = valid.max()

    if max_value == min_value:
        result = pd.Series(
            50.0,
            index=series.index,
        )
        result.loc[values.isna()] = np.nan
        return result

    return (values - min_value) / (max_value - min_value) * 100


# -------------------------------------------------------------------
# Radar matrix
# -------------------------------------------------------------------


def prepare_radar_data(
    financial_df: pd.DataFrame,
    peer_percentiles: pd.DataFrame,
) -> pd.DataFrame:
    """
    Combine percentile metrics and composite scores.
    """

    percentile_matrix = build_percentile_matrix(peer_percentiles)

    composite = load_composite_scores(financial_df)

    composite["Composite Score"] = normalize_composite_score(
        composite["composite_quality_score"]
    )

    composite = composite[
        [
            "company_id",
            "Composite Score",
        ]
    ]

    radar_df = percentile_matrix.merge(
        composite,
        on="company_id",
        how="outer",
    )

    return radar_df


# -------------------------------------------------------------------
# Nifty 100 reference
# -------------------------------------------------------------------


def calculate_nifty100_average(
    radar_df: pd.DataFrame,
) -> pd.Series:
    """
    Calculate Nifty 100 average radar profile.
    """

    averages = {}

    for axis in AXES:
        if axis not in radar_df.columns:
            averages[axis] = np.nan
            continue

        averages[axis] = pd.to_numeric(
            radar_df[axis],
            errors="coerce",
        ).mean()

    return pd.Series(averages)


# -------------------------------------------------------------------
# Close polygon
# -------------------------------------------------------------------


def close_polygon(values):
    """Close radar polygon."""

    return values + values[:1]


# -------------------------------------------------------------------
# Plot radar
# -------------------------------------------------------------------


def plot_radar(
    company_id: str,
    company_values: pd.Series,
    reference_values: pd.Series,
    reference_label: str,
    output_path: Path,
):
    """
    Generate and save a single radar chart.
    """

    labels = AXES
    number_of_axes = len(labels)

    angles = np.linspace(
        0,
        2 * np.pi,
        number_of_axes,
        endpoint=False,
    ).tolist()

    angles += angles[:1]

    company = []

    reference = []

    for axis in labels:
        company_value = pd.to_numeric(
            pd.Series([company_values.get(axis)]),
            errors="coerce",
        ).iloc[0]

        reference_value = pd.to_numeric(
            pd.Series([reference_values.get(axis)]),
            errors="coerce",
        ).iloc[0]

        # Missing values are represented as zero
        # only for plotting, while the underlying DB
        # remains unchanged.
        company.append(0.0 if pd.isna(company_value) else float(company_value))

        reference.append(0.0 if pd.isna(reference_value) else float(reference_value))

    company = close_polygon(company)
    reference = close_polygon(reference)

    fig, ax = plt.subplots(
        figsize=(9, 9),
        subplot_kw={
            "polar": True,
        },
    )

    # ---------------------------------------------------------------
    # Direction and starting position
    # ---------------------------------------------------------------

    ax.set_theta_offset(np.pi / 2)

    ax.set_theta_direction(-1)

    # ---------------------------------------------------------------
    # Company polygon
    # ---------------------------------------------------------------

    ax.plot(
        angles,
        company,
        linewidth=2,
        label=company_id,
    )

    ax.fill(
        angles,
        company,
        alpha=0.20,
    )

    # ---------------------------------------------------------------
    # Reference polygon
    # ---------------------------------------------------------------

    ax.plot(
        angles,
        reference,
        linestyle="--",
        linewidth=2,
        label=reference_label,
    )

    # ---------------------------------------------------------------
    # Axis labels
    # ---------------------------------------------------------------

    ax.set_xticks(angles[:-1])

    ax.set_xticklabels(
        labels,
        fontsize=11,
    )

    ax.set_ylim(
        0,
        100,
    )

    ax.set_yticks([20, 40, 60, 80, 100])

    ax.set_yticklabels(
        [
            "20",
            "40",
            "60",
            "80",
            "100",
        ],
        fontsize=9,
    )

    ax.set_title(
        f"{company_id} — Peer Radar",
        fontsize=16,
        fontweight="bold",
        pad=25,
    )

    ax.legend(
        loc="upper right",
        bbox_to_anchor=(1.25, 1.12),
        fontsize=10,
    )

    ax.grid(
        linewidth=0.7,
        alpha=0.6,
    )

    plt.tight_layout()

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    fig.savefig(
        output_path,
        dpi=150,
        bbox_inches="tight",
    )

    plt.close(fig)


# -------------------------------------------------------------------
# Generate all charts
# -------------------------------------------------------------------


def generate_radar_charts(
    radar_df: pd.DataFrame,
):
    """
    Generate radar charts for all companies.

    Companies with peer groups:
        reference = peer-group average

    Companies without peer groups:
        reference = Nifty 100 average
    """

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    nifty_average = calculate_nifty100_average(radar_df)

    generated = 0
    peer_charts = 0
    standalone_charts = 0

    # ---------------------------------------------------------------
    # Iterate through companies
    # ---------------------------------------------------------------

    for _, company_row in radar_df.iterrows():
        company_id = str(company_row["company_id"]).strip().upper()

        if not company_id:
            continue

        peer_group = company_row.get("peer_group_name")

        company_values = company_row[AXES]

        # -----------------------------------------------------------
        # Peer-group chart
        # -----------------------------------------------------------

        if pd.notna(peer_group) and str(peer_group).strip() != "":
            peer_members = radar_df[radar_df["peer_group_name"] == peer_group]

            reference_values = (
                peer_members[AXES]
                .apply(
                    pd.to_numeric,
                    errors="coerce",
                )
                .mean()
            )

            reference_label = f"{peer_group} Average"

            peer_charts += 1

        # -----------------------------------------------------------
        # Standalone chart
        # -----------------------------------------------------------

        else:
            reference_values = nifty_average

            reference_label = "Nifty 100 Average"

            standalone_charts += 1

        output_path = OUTPUT_DIR / f"{company_id}_radar.png"

        plot_radar(
            company_id=company_id,
            company_values=company_values,
            reference_values=reference_values,
            reference_label=reference_label,
            output_path=output_path,
        )

        generated += 1

        print(f"Generated: {output_path.name}")

    print()
    print("========== RADAR SUMMARY ==========")
    print(f"Charts generated      : {generated}")
    print(f"Peer-group charts     : {peer_charts}")
    print(f"Standalone charts     : {standalone_charts}")
    print(f"Output directory      : {OUTPUT_DIR}")


# -------------------------------------------------------------------
# Main
# -------------------------------------------------------------------


def main():

    print("Starting Day 19 radar chart generation...")

    print(f"Database: {DB_PATH}")

    print(f"Peer groups: {PEER_GROUPS_PATH}")

    print(f"Output: {OUTPUT_DIR}")

    conn = get_connection()

    try:
        # -----------------------------------------------------------
        # Load data
        # -----------------------------------------------------------

        print()
        print("========== DATA LOAD ==========")

        financial_df = load_latest_financial_data(conn)

        print(f"Financial companies : {len(financial_df)}")

        peer_df = load_peer_groups()

        print(f"Peer assignments    : {len(peer_df)}")

        peer_percentiles = load_peer_percentiles(conn)

        print(f"Peer percentile rows: {len(peer_percentiles)}")

        # -----------------------------------------------------------
        # Merge peer assignments
        # -----------------------------------------------------------

        financial_df["company_id"] = (
            financial_df["company_id"].astype(str).str.strip().str.upper()
        )

        radar_df = prepare_radar_data(
            financial_df,
            peer_percentiles,
        )

        radar_df = radar_df.merge(
            peer_df,
            on="company_id",
            how="left",
            suffixes=("", "_peer"),
        )

        # Prefer the explicit Excel assignment.
        if "peer_group_name_peer" in radar_df.columns:
            radar_df["peer_group_name"] = radar_df["peer_group_name_peer"]

            radar_df = radar_df.drop(columns=["peer_group_name_peer"])

        # -----------------------------------------------------------
        # Generate
        # -----------------------------------------------------------

        print()
        print("========== RADAR GENERATION ==========")

        generate_radar_charts(radar_df)

    finally:
        conn.close()

    print()
    print("Day 19 radar chart generation completed.")


if __name__ == "__main__":
    main()
