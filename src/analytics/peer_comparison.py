"""
Day 20 — Peer Comparison Excel Report

Generates:
    output/peer_comparison.xlsx

Requirements:
    - 11 peer-group sheets
    - 20 metric/rank columns
    - percentile colour coding
    - benchmark company highlighting
    - peer-group median row

Data sources:
    SQLite:
        financial_ratios
        peer_percentiles
        companies

    Excel:
        data/raw/peer_groups.xlsx
"""

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# -------------------------------------------------------------------
# Paths
# -------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "data" / "db" / "nifty100.db"
PEER_GROUPS_PATH = BASE_DIR / "data" / "raw" / "peer_groups.xlsx"
OUTPUT_PATH = BASE_DIR / "output" / "peer_comparison.xlsx"


# -------------------------------------------------------------------
# Configuration
# -------------------------------------------------------------------

METRICS = [
    ("ROE", "return_on_equity_pct", "ROE"),
    ("ROCE", "return_on_capital_employed_pct", "ROCE"),
    ("Net Profit Margin", "net_profit_margin_pct", "Net Profit Margin"),
    ("D/E", "debt_to_equity", "D/E"),
    ("FCF", "free_cash_flow_cr", "FCF"),
    ("PAT CAGR 5yr", "pat_cagr_5yr", "PAT CAGR 5yr"),
    ("Revenue CAGR 5yr", "revenue_cagr_5yr", "Revenue CAGR 5yr"),
    ("EPS CAGR 5yr", "eps_cagr_5yr", "EPS CAGR 5yr"),
    ("Interest Coverage", "interest_coverage", "Interest Coverage"),
    ("Asset Turnover", "asset_turnover", "Asset Turnover"),
    ("Composite Score", "composite_quality_score", "Composite Score"),
]


PERCENTILE_METRICS = {
    "ROE": "ROE",
    "ROCE": "ROCE",
    "Net Profit Margin": "Net Profit Margin",
    "D/E": "D/E",
    "FCF": "FCF",
    "PAT CAGR 5yr": "PAT CAGR 5yr",
    "Revenue CAGR 5yr": "Revenue CAGR 5yr",
    "EPS CAGR 5yr": "EPS CAGR 5yr",
    "Interest Coverage": "Interest Coverage",
    "Asset Turnover": "Asset Turnover",
}


# -------------------------------------------------------------------
# Formatting
# -------------------------------------------------------------------

GREEN_FILL = PatternFill(
    fill_type="solid",
    fgColor="C6EFCE",
)

YELLOW_FILL = PatternFill(
    fill_type="solid",
    fgColor="FFEB9C",
)

RED_FILL = PatternFill(
    fill_type="solid",
    fgColor="FFC7CE",
)

BENCHMARK_FILL = PatternFill(
    fill_type="solid",
    fgColor="FFD966",
)

HEADER_FILL = PatternFill(
    fill_type="solid",
    fgColor="1F4E78",
)

MEDIAN_FILL = PatternFill(
    fill_type="solid",
    fgColor="D9EAF7",
)

WHITE_FONT = Font(
    color="FFFFFF",
    bold=True,
)

BOLD_FONT = Font(
    bold=True,
)

THIN_BORDER = Border(
    bottom=Side(
        style="thin",
        color="D9E1F2",
    )
)


# -------------------------------------------------------------------
# Database
# -------------------------------------------------------------------


def get_connection():
    """Return SQLite connection."""
    return sqlite3.connect(DB_PATH)


# -------------------------------------------------------------------
# Peer-group loader
# -------------------------------------------------------------------


def load_peer_groups() -> pd.DataFrame:
    """
    Load peer-group assignments.

    Expected logical columns:
        company_id
        peer_group_name

    Optional benchmark columns are detected automatically.
    """

    if not PEER_GROUPS_PATH.exists():
        raise FileNotFoundError(f"Peer group file not found: {PEER_GROUPS_PATH}")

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

        df["source_sheet"] = sheet

        frames.append(df)

    if not frames:
        raise ValueError("No usable peer-group sheets found.")

    peers = pd.concat(
        frames,
        ignore_index=True,
    )

    # ---------------------------------------------------------------
    # Company column
    # ---------------------------------------------------------------

    company_candidates = [
        "company_id",
        "ticker",
        "symbol",
        "company",
    ]

    company_col = next(
        (col for col in company_candidates if col in peers.columns),
        None,
    )

    if company_col is None:
        raise ValueError(
            "Could not identify company_id in "
            "peer_groups.xlsx. "
            f"Columns: {list(peers.columns)}"
        )

    # ---------------------------------------------------------------
    # Peer group column
    # ---------------------------------------------------------------

    peer_candidates = [
        "peer_group_name",
        "peer_group",
        "group",
    ]

    peer_col = next(
        (col for col in peer_candidates if col in peers.columns),
        None,
    )

    if peer_col is None:
        raise ValueError(
            "Could not identify peer_group_name in "
            "peer_groups.xlsx. "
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

    # ---------------------------------------------------------------
    # Detect optional benchmark column
    # ---------------------------------------------------------------

    benchmark_candidates = [
        "benchmark",
        "is_benchmark",
        "benchmark_company",
        "benchmark_flag",
        "is_benchmark_company",
    ]

    benchmark_col = next(
        (col for col in benchmark_candidates if col in peers.columns),
        None,
    )

    if benchmark_col:
        peers["_benchmark"] = (
            peers[benchmark_col]
            .astype(str)
            .str.lower()
            .isin(
                [
                    "1",
                    "true",
                    "yes",
                    "y",
                    "benchmark",
                ]
            )
        )
    else:
        peers["_benchmark"] = False

    peers = peers[
        [
            "company_id",
            "peer_group_name",
            "_benchmark",
        ]
    ].drop_duplicates()

    return peers


# -------------------------------------------------------------------
# Financial data
# -------------------------------------------------------------------


def load_latest_financial_data(
    conn: sqlite3.Connection,
) -> pd.DataFrame:
    """
    Load latest financial_ratios row for each company.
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
    """Load Day 18 peer percentile rankings."""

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
# Company names
# -------------------------------------------------------------------


def load_company_names(
    conn: sqlite3.Connection,
) -> pd.DataFrame:
    """
    Load company names from the companies table.

    companies.id is the company identifier used by
    financial_ratios.company_id.
    """

    query = """
        SELECT
            id AS company_id,
            company_name
        FROM companies
    """

    return pd.read_sql_query(
        query,
        conn,
    )


# -------------------------------------------------------------------
# Benchmark selection
# -------------------------------------------------------------------


def select_benchmarks(
    peers: pd.DataFrame,
    financial_df: pd.DataFrame,
) -> dict:
    """
    Select one benchmark company per peer group.

    Priority:
        1. Explicit benchmark in peer_groups.xlsx
        2. Highest composite_quality_score
        3. First company alphabetically
    """

    benchmarks = {}

    merged = peers.merge(
        financial_df[
            [
                "company_id",
                "composite_quality_score",
            ]
        ],
        on="company_id",
        how="left",
    )

    for peer_group, group in merged.groupby(
        "peer_group_name",
        dropna=True,
    ):
        explicit = group[group["_benchmark"]]

        if not explicit.empty:
            benchmarks[peer_group] = explicit.iloc[0]["company_id"]
            continue

        scores = pd.to_numeric(
            group["composite_quality_score"],
            errors="coerce",
        )

        if scores.notna().any():
            idx = scores.idxmax()

            benchmarks[peer_group] = group.loc[
                idx,
                "company_id",
            ]

        else:
            benchmarks[peer_group] = group.sort_values("company_id").iloc[0][
                "company_id"
            ]

    return benchmarks


# -------------------------------------------------------------------
# Build comparison dataframe
# -------------------------------------------------------------------


def build_comparison_data(
    financial_df: pd.DataFrame,
    company_names: pd.DataFrame,
    peer_percentiles: pd.DataFrame,
    peer_groups: pd.DataFrame,
) -> pd.DataFrame:
    """
    Build one row per company with:

        company_id
        company_name
        peer_group_name
        10 financial metrics
        10 percentile columns
        Composite Score
    """

    financial_df = financial_df.copy()

    financial_df["company_id"] = (
        financial_df["company_id"].astype(str).str.strip().str.upper()
    )

    company_names = company_names.copy()

    company_names["company_id"] = (
        company_names["company_id"].astype(str).str.strip().str.upper()
    )

    peer_groups = peer_groups.copy()

    peer_groups["company_id"] = (
        peer_groups["company_id"].astype(str).str.strip().str.upper()
    )

    # ---------------------------------------------------------------
    # Base data
    # ---------------------------------------------------------------

    df = financial_df.merge(
        company_names,
        on="company_id",
        how="left",
    )

    df = df.merge(
        peer_groups[
            [
                "company_id",
                "peer_group_name",
            ]
        ].drop_duplicates("company_id"),
        on="company_id",
        how="left",
    )

    # ---------------------------------------------------------------
    # Percentiles
    # ---------------------------------------------------------------

    pp = peer_percentiles.copy()

    pp["company_id"] = pp["company_id"].astype(str).str.strip().str.upper()

    percentile_pivot = pp.pivot_table(
        index="company_id",
        columns="metric",
        values="percentile_rank",
        aggfunc="first",
    ).reset_index()

    percentile_pivot.columns.name = None

    percentile_pivot = percentile_pivot.rename(
        columns={
            metric: f"{metric} Percentile" for metric in PERCENTILE_METRICS.values()
        }
    )

    df = df.merge(
        percentile_pivot,
        on="company_id",
        how="left",
    )

    return df


# -------------------------------------------------------------------
# Column selection
# -------------------------------------------------------------------


def create_sheet_dataframe(
    group_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Create final Excel sheet layout.

    2 identifier columns +
    10 metric columns +
    10 percentile columns +
    Composite Score included in metric section.

    Total = 22 columns including identifiers.
    """

    output = pd.DataFrame()

    output["company_id"] = group_df["company_id"]

    output["company_name"] = group_df["company_name"]

    for display_name, db_column, _ in METRICS:
        if db_column in group_df.columns:
            output[display_name] = pd.to_numeric(
                group_df[db_column],
                errors="coerce",
            )

        else:
            output[display_name] = np.nan

        # Composite Score has no Day 18 percentile.
        # We calculate its peer-relative percentile below.
        if display_name != "Composite Score":
            percentile_column = f"{PERCENTILE_METRICS[display_name]} Percentile"

            if percentile_column in group_df.columns:
                output[percentile_column] = (
                    pd.to_numeric(
                        group_df[percentile_column],
                        errors="coerce",
                    )
                    * 100
                )

            else:
                output[percentile_column] = np.nan

    # ---------------------------------------------------------------
    # Composite Score percentile
    # ---------------------------------------------------------------

    output["Composite Score Percentile"] = calculate_group_percentile(
        output["Composite Score"]
    )

    return output


# -------------------------------------------------------------------
# Percentile calculation for composite score
# -------------------------------------------------------------------


def calculate_group_percentile(
    series: pd.Series,
) -> pd.Series:
    """
    Calculate percentile within a peer group.

    Output is 0–100.
    """

    values = pd.to_numeric(
        series,
        errors="coerce",
    )

    valid_count = values.notna().sum()

    if valid_count == 0:
        return pd.Series(
            np.nan,
            index=series.index,
        )

    if valid_count == 1:
        result = pd.Series(
            np.nan,
            index=series.index,
        )

        result.loc[values.notna()] = 100.0

        return result

    ranks = values.rank(
        method="min",
        ascending=True,
    )

    return (ranks - 1) / (valid_count - 1) * 100


# -------------------------------------------------------------------
# Sheet name sanitization
# -------------------------------------------------------------------


def sanitize_sheet_name(
    name: str,
    used_names: set,
) -> str:
    """Return Excel-safe unique sheet name."""

    invalid_chars = [
        "\\",
        "/",
        "*",
        "?",
        ":",
        "[",
        "]",
    ]

    clean = str(name)

    for char in invalid_chars:
        clean = clean.replace(
            char,
            "_",
        )

    clean = clean[:31]

    if not clean:
        clean = "Peer Group"

    original = clean
    counter = 1

    while clean in used_names:
        suffix = f"_{counter}"

        clean = original[: 31 - len(suffix)] + suffix

        counter += 1

    used_names.add(clean)

    return clean


# -------------------------------------------------------------------
# Excel formatting
# -------------------------------------------------------------------


def apply_percentile_formatting(
    ws,
    header_row: int,
    first_data_row: int,
    last_data_row: int,
):
    """Apply green/yellow/red formatting to percentile cells."""

    headers = {
        ws.cell(
            header_row,
            column,
        ).value: column
        for column in range(
            1,
            ws.max_column + 1,
        )
    }

    for header, column in headers.items():
        if not header:
            continue

        if not str(header).endswith("Percentile"):
            continue

        for row in range(
            first_data_row,
            last_data_row + 1,
        ):
            cell = ws.cell(
                row,
                column,
            )

            if cell.value is None:
                continue

            try:
                value = float(cell.value)
            except (
                TypeError,
                ValueError,
            ):
                continue

            if value >= 75:
                cell.fill = GREEN_FILL

            elif value <= 25:
                cell.fill = RED_FILL

            else:
                cell.fill = YELLOW_FILL

            cell.number_format = "0.0"


# -------------------------------------------------------------------
# Benchmark highlighting
# -------------------------------------------------------------------


def highlight_benchmark_row(
    ws,
    company_id: str,
    first_data_row: int,
    last_data_row: int,
):
    """Highlight the benchmark company's complete row."""

    for row in range(
        first_data_row,
        last_data_row + 1,
    ):
        if (
            str(
                ws.cell(
                    row,
                    1,
                ).value
            )
            .strip()
            .upper()
            == str(company_id).strip().upper()
        ):
            for column in range(
                1,
                ws.max_column + 1,
            ):
                ws.cell(
                    row,
                    column,
                ).fill = BENCHMARK_FILL

                ws.cell(
                    row,
                    column,
                ).font = BOLD_FONT

            break


# -------------------------------------------------------------------
# Median row
# -------------------------------------------------------------------


def add_median_row(
    ws,
    first_data_row: int,
    last_data_row: int,
):
    """
    Add peer-group median row.

    Median is calculated for every numerical metric
    and percentile column.
    """

    median_row = last_data_row + 2

    ws.cell(
        median_row,
        1,
        "Peer Group Median",
    )

    ws.cell(
        median_row,
        1,
    ).font = BOLD_FONT

    ws.cell(
        median_row,
        1,
    ).fill = MEDIAN_FILL

    for column in range(
        2,
        ws.max_column + 1,
    ):
        values = []

        for row in range(
            first_data_row,
            last_data_row + 1,
        ):
            value = ws.cell(
                row,
                column,
            ).value

            if isinstance(
                value,
                (int, float),
            ) and not pd.isna(value):
                values.append(float(value))

        if values:
            ws.cell(
                median_row,
                column,
                float(np.median(values)),
            )

            ws.cell(
                median_row,
                column,
            ).fill = MEDIAN_FILL

            ws.cell(
                median_row,
                column,
            ).font = BOLD_FONT

    return median_row


# -------------------------------------------------------------------
# Worksheet formatting
# -------------------------------------------------------------------


def format_worksheet(
    ws,
    benchmark_company: str,
):
    """Apply all worksheet formatting."""

    header_row = 1

    first_data_row = 2

    last_data_row = ws.max_row

    # ---------------------------------------------------------------
    # Header
    # ---------------------------------------------------------------

    for cell in ws[header_row]:
        cell.fill = HEADER_FILL
        cell.font = WHITE_FONT
        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True,
        )

    ws.row_dimensions[header_row].height = 35

    # ---------------------------------------------------------------
    # Data rows
    # ---------------------------------------------------------------

    for row in ws.iter_rows(
        min_row=first_data_row,
        max_row=last_data_row,
    ):
        for cell in row:
            cell.border = THIN_BORDER
            cell.alignment = Alignment(
                vertical="center",
            )

    # ---------------------------------------------------------------
    # Percentile colors
    # ---------------------------------------------------------------

    apply_percentile_formatting(
        ws,
        header_row,
        first_data_row,
        last_data_row,
    )

    # ---------------------------------------------------------------
    # Benchmark
    # ---------------------------------------------------------------

    highlight_benchmark_row(
        ws,
        benchmark_company,
        first_data_row,
        last_data_row,
    )

    # ---------------------------------------------------------------
    # Median
    # ---------------------------------------------------------------

    median_row = add_median_row(
        ws,
        first_data_row,
        last_data_row,
    )

    # ---------------------------------------------------------------
    # Number formats
    # ---------------------------------------------------------------

    percentile_columns = []

    for column in range(
        1,
        ws.max_column + 1,
    ):
        header = ws.cell(
            1,
            column,
        ).value

        if header and str(header).endswith("Percentile"):
            percentile_columns.append(column)

    for column in range(
        1,
        ws.max_column + 1,
    ):
        header = ws.cell(
            1,
            column,
        ).value

        if column in percentile_columns:
            for row in range(
                2,
                median_row + 1,
            ):
                ws.cell(
                    row,
                    column,
                ).number_format = "0.0"

        elif column > 2:
            for row in range(
                2,
                median_row + 1,
            ):
                ws.cell(
                    row,
                    column,
                ).number_format = "0.00"

    # ---------------------------------------------------------------
    # Freeze panes
    # ---------------------------------------------------------------

    ws.freeze_panes = "C2"

    # ---------------------------------------------------------------
    # Auto filter
    # ---------------------------------------------------------------

    ws.auto_filter.ref = f"A1:{get_column_letter(ws.max_column)}{last_data_row}"

    # ---------------------------------------------------------------
    # Column widths
    # ---------------------------------------------------------------

    for column in range(
        1,
        ws.max_column + 1,
    ):
        letter = get_column_letter(column)

        header = ws.cell(
            1,
            column,
        ).value

        if column == 1:
            width = 16

        elif column == 2:
            width = 28

        elif header and "Percentile" in str(header):
            width = 18

        else:
            width = 18

        ws.column_dimensions[letter].width = width

    # ---------------------------------------------------------------
    # Median label
    # ---------------------------------------------------------------

    ws.cell(
        median_row,
        1,
    ).alignment = Alignment(
        horizontal="left",
    )


# -------------------------------------------------------------------
# Generate workbook
# -------------------------------------------------------------------


def generate_workbook(
    comparison_df: pd.DataFrame,
    benchmarks: dict,
):
    """Generate the final Excel workbook."""

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if OUTPUT_PATH.exists():
        OUTPUT_PATH.unlink()

    used_sheet_names = set()

    with pd.ExcelWriter(
        OUTPUT_PATH,
        engine="openpyxl",
    ) as writer:
        peer_groups = (
            comparison_df["peer_group_name"].dropna().drop_duplicates().tolist()
        )

        peer_groups = sorted(
            peer_groups,
            key=lambda x: str(x),
        )

        for peer_group in peer_groups:
            group_df = comparison_df[
                comparison_df["peer_group_name"] == peer_group
            ].copy()

            if group_df.empty:
                continue

            # -------------------------------------------------------
            # Build sheet
            # -------------------------------------------------------

            sheet_df = create_sheet_dataframe(group_df)

            # Sort companies alphabetically.
            sheet_df = sheet_df.sort_values("company_id").reset_index(drop=True)

            sheet_name = sanitize_sheet_name(
                peer_group,
                used_sheet_names,
            )

            sheet_df.to_excel(
                writer,
                sheet_name=sheet_name,
                index=False,
            )

    # ---------------------------------------------------------------
    # Open workbook for formatting
    # ---------------------------------------------------------------

    wb = load_workbook(OUTPUT_PATH)

    for ws in wb.worksheets:
        peer_group = ws.title

        # Match sanitized worksheet name
        # back to benchmark.
        benchmark_company = None

        for group_name, company_id in benchmarks.items():
            safe_name = group_name

            invalid_chars = [
                "\\",
                "/",
                "*",
                "?",
                ":",
                "[",
                "]",
            ]

            for char in invalid_chars:
                safe_name = safe_name.replace(
                    char,
                    "_",
                )

            safe_name = safe_name[:31]

            if safe_name == peer_group:
                benchmark_company = company_id
                break

        if benchmark_company is None:
            # Fallback to first company.
            benchmark_company = ws.cell(
                2,
                1,
            ).value

        format_worksheet(
            ws,
            benchmark_company,
        )

        # -----------------------------------------------------------
        # Sheet title / tab
        # -----------------------------------------------------------

        ws.sheet_view.showGridLines = False

    wb.save(OUTPUT_PATH)


# -------------------------------------------------------------------
# Validation
# -------------------------------------------------------------------


def validate_workbook():
    """Validate generated workbook."""

    if not OUTPUT_PATH.exists():
        raise FileNotFoundError(f"Workbook was not generated: {OUTPUT_PATH}")

    wb = load_workbook(
        OUTPUT_PATH,
        read_only=True,
    )

    print()
    print("========== WORKBOOK VALIDATION ==========")

    print(f"Sheets generated : {len(wb.sheetnames)}")

    for sheet in wb.sheetnames:
        ws = wb[sheet]

        print(f"  {sheet:<30} {ws.max_row - 2} companies")

    if len(wb.sheetnames) == 11:
        print("PASS: Exactly 11 peer-group sheets generated.")

    else:
        print("WARNING: Expected 11 peer-group sheets.")

    wb.close()


# -------------------------------------------------------------------
# Main
# -------------------------------------------------------------------


def main():

    print("Starting Day 20 peer comparison report...")

    print(f"Database: {DB_PATH}")

    print(f"Peer groups: {PEER_GROUPS_PATH}")

    print(f"Output: {OUTPUT_PATH}")

    conn = get_connection()

    try:
        # -----------------------------------------------------------
        # Load data
        # -----------------------------------------------------------

        print()
        print("========== DATA LOAD ==========")

        financial_df = load_latest_financial_data(conn)

        print(f"Financial companies : {len(financial_df)}")

        company_names = load_company_names(conn)

        print(f"Company names       : {len(company_names)}")

        peer_percentiles = load_peer_percentiles(conn)

        print(f"Peer percentile rows: {len(peer_percentiles)}")

        peer_groups = load_peer_groups()

        print(f"Peer assignments    : {len(peer_groups)}")

        # -----------------------------------------------------------
        # Benchmarks
        # -----------------------------------------------------------

        print()
        print("========== BENCHMARK SELECTION ==========")

        benchmarks = select_benchmarks(
            peer_groups,
            financial_df,
        )

        for group, company in sorted(benchmarks.items()):
            print(f"{group:<30} -> {company}")

        # -----------------------------------------------------------
        # Build comparison data
        # -----------------------------------------------------------

        print()
        print("========== BUILDING COMPARISON DATA ==========")

        comparison_df = build_comparison_data(
            financial_df,
            company_names,
            peer_percentiles,
            peer_groups,
        )

        print(f"Comparison rows : {len(comparison_df)}")

        # -----------------------------------------------------------
        # Generate workbook
        # -----------------------------------------------------------

        print()
        print("========== EXCEL GENERATION ==========")

        generate_workbook(
            comparison_df,
            benchmarks,
        )

        # -----------------------------------------------------------
        # Validate
        # -----------------------------------------------------------

        validate_workbook()

    finally:
        conn.close()

    print()
    print("Day 20 peer comparison report completed.")


if __name__ == "__main__":
    main()
