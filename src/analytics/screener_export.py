"""
Day 17 - Screener Export
========================

Generates:
    output/screener_output.xlsx

Sheets:
    1. Quality Compounder
    2. Value Pick
    3. Growth Accelerator
    4. Dividend Champion
    5. Debt-Free Blue Chip
    6. Turnaround Watch

Day 17 requirements:
    - Composite quality score 0-100
    - One sheet per preset
    - Exactly 20 KPI columns
    - Sorted by composite_quality_score descending
    - Green fill = preset threshold passed
    - Red fill = preset threshold failed
    - Preserve legitimate duplicate business records
"""

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.analytics.composite_score import (
    calculate_composite_score,
    calculate_sector_relative_score,
)

# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "data" / "db" / "nifty100.db"
OUTPUT_DIR = BASE_DIR / "output"
OUTPUT_FILE = OUTPUT_DIR / "screener_output.xlsx"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# PRESET DEFINITIONS
# ============================================================

PRESETS = {
    "Quality Compounder": {
        "conditions": [
            "return_on_equity_pct > 15",
            "debt_to_equity < 1",
            "free_cash_flow_cr > 0",
            "revenue_cagr_5yr > 10",
        ]
    },
    "Value Pick": {
        "conditions": [
            "price_to_earnings < 20",
            "price_to_book < 3",
            "debt_to_equity < 2",
            "dividend_yield_pct > 1",
        ]
    },
    "Growth Accelerator": {
        "conditions": [
            "pat_cagr_5yr > 20",
            "revenue_cagr_5yr > 15",
            "debt_to_equity < 2",
        ]
    },
    "Dividend Champion": {
        "conditions": [
            "dividend_yield_pct > 2",
            "dividend_payout_ratio_pct < 80",
            "free_cash_flow_cr > 0",
        ]
    },
    "Debt-Free Blue Chip": {
        "conditions": [
            "debt_to_equity == 0",
            "return_on_equity_pct > 12",
            "sales > 5000",
        ]
    },
    "Turnaround Watch": {
        "conditions": [
            "revenue_cagr_3yr > 10",
            "free_cash_flow_cr > 0",
            "debt_declining == True",
        ]
    },
}


# ============================================================
# EXACT 20 KPI COLUMNS
# ============================================================

EXPORT_KPI_COLUMNS = [
    # --------------------------------------------------------
    # Profitability - 3 KPIs
    # --------------------------------------------------------
    "return_on_equity_pct",
    "return_on_capital_employed_pct",
    "net_profit_margin_pct",
    # --------------------------------------------------------
    # Cash Quality - 3 KPIs
    # --------------------------------------------------------
    "fcf_cagr",
    "cfo_pat_ratio",
    "fcf_positive_flag",
    # --------------------------------------------------------
    # Growth - 2 KPIs
    # --------------------------------------------------------
    "revenue_cagr_5yr",
    "pat_cagr_5yr",
    # --------------------------------------------------------
    # Leverage - 2 KPIs
    # --------------------------------------------------------
    "debt_to_equity",
    "interest_coverage",
    # --------------------------------------------------------
    # Supporting KPIs - 10 KPIs
    # --------------------------------------------------------
    "free_cash_flow_cr",
    "cash_from_operations_cr",
    "sales",
    "capex_cr",
    "return_on_assets_pct",
    "asset_turnover",
    "earnings_per_share",
    "book_value_per_share",
    "dividend_payout_ratio_pct",
    "total_debt_cr",
]


# ============================================================
# FINAL OUTPUT COLUMNS
#
# 3 identifiers
# + 20 KPIs
# + 2 composite scores
# = 25 columns
# ============================================================

EXPORT_COLUMNS = [
    "company_id",
    "year",
    "broad_sector",
    *EXPORT_KPI_COLUMNS,
    "composite_raw_score",
    "composite_quality_score",
]


# ============================================================
# INTERNAL FILTER COLUMNS
#
# These are used by presets but intentionally NOT exported.
# ============================================================

INTERNAL_FILTER_COLUMNS = [
    "price_to_earnings",
    "price_to_book",
    "dividend_yield_pct",
    "revenue_cagr_3yr",
    "debt_declining",
]


# ============================================================
# THRESHOLDS
# ============================================================

THRESHOLDS = {
    "Quality Compounder": {
        "return_on_equity_pct": ("gt", 15),
        "debt_to_equity": ("lt", 1),
        "free_cash_flow_cr": ("gt", 0),
        "revenue_cagr_5yr": ("gt", 10),
    },
    "Value Pick": {
        "price_to_earnings": ("lt", 20),
        "price_to_book": ("lt", 3),
        "debt_to_equity": ("lt", 2),
        "dividend_yield_pct": ("gt", 1),
    },
    "Growth Accelerator": {
        "pat_cagr_5yr": ("gt", 20),
        "revenue_cagr_5yr": ("gt", 15),
        "debt_to_equity": ("lt", 2),
    },
    "Dividend Champion": {
        "dividend_yield_pct": ("gt", 2),
        "dividend_payout_ratio_pct": ("lt", 80),
        "free_cash_flow_cr": ("gt", 0),
    },
    "Debt-Free Blue Chip": {
        "debt_to_equity": ("eq", 0),
        "return_on_equity_pct": ("gt", 12),
        "sales": ("gt", 5000),
    },
    "Turnaround Watch": {
        "revenue_cagr_3yr": ("gt", 10),
        "free_cash_flow_cr": ("gt", 0),
        "debt_declining": ("eq", True),
    },
}


# ============================================================
# DATABASE HELPERS
# ============================================================


def get_table_names(conn):
    """Return all SQLite table names."""

    tables = pd.read_sql(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        """,
        conn,
    )

    return set(tables["name"].tolist())


def get_table_columns(conn, table_name):
    """Return column names for a table."""

    info = pd.read_sql(
        f"PRAGMA table_info({table_name})",
        conn,
    )

    return set(info["name"].tolist())


# ============================================================
# DATABASE LOADER
# ============================================================


def load_database_data() -> pd.DataFrame:
    """
    Load financial ratios and supporting P&L data.

    No deduplication is performed.
    """

    print("\n========== DATABASE LOAD ==========")
    print(f"Database: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)

    ratios = pd.read_sql(
        "SELECT * FROM financial_ratios",
        conn,
    )

    pl_columns = get_table_columns(
        conn,
        "profitandloss",
    )

    requested_pl_columns = [
        "company_id",
        "year",
        "sales",
        "net_profit",
    ]

    requested_pl_columns = [
        column for column in requested_pl_columns if column in pl_columns
    ]

    profit_loss = pd.read_sql(
        f"""
        SELECT
            {", ".join(requested_pl_columns)}
        FROM profitandloss
        """,
        conn,
    )

    conn.close()

    print(f"financial_ratios rows : {len(ratios)}")

    print(f"profitandloss rows    : {len(profit_loss)}")

    # --------------------------------------------------------
    # Merge without deduplication.
    # --------------------------------------------------------

    df = ratios.merge(
        profit_loss,
        on=["company_id", "year"],
        how="left",
        suffixes=("", "_pl"),
    )

    # --------------------------------------------------------
    # Resolve sales.
    # --------------------------------------------------------

    if "sales_pl" in df.columns:
        if "sales" in df.columns:
            df["sales"] = df["sales"].fillna(df["sales_pl"])
        else:
            df["sales"] = df["sales_pl"]

        df.drop(
            columns=["sales_pl"],
            inplace=True,
        )

    return df


# ============================================================
# FCF CAGR
# ============================================================


def calculate_fcf_cagr(
    df: pd.DataFrame,
    years: int = 5,
) -> pd.Series:
    """
    Calculate FCF CAGR.

    Requires exact year difference.

    Valid only when:
        start FCF > 0
        end FCF >= 0
    """

    result = pd.Series(
        np.nan,
        index=df.index,
        dtype=float,
    )

    working = df.copy()

    working["_year_num"] = (
        working["year"].astype(str).str.extract(r"(\d{4})")[0].astype(float)
    )

    working = working.sort_values(
        [
            "company_id",
            "_year_num",
        ]
    )

    for company_id, group in working.groupby(
        "company_id",
        sort=False,
    ):
        group = group.sort_values("_year_num")

        for current_idx in group.index:
            current_year = group.loc[
                current_idx,
                "_year_num",
            ]

            if pd.isna(current_year):
                continue

            target_year = current_year - years

            candidates = group[group["_year_num"] == target_year]

            if candidates.empty:
                continue

            # Preserve legitimate records.
            start_idx = candidates.index[-1]

            start_value = pd.to_numeric(
                group.loc[
                    start_idx,
                    "free_cash_flow_cr",
                ],
                errors="coerce",
            )

            end_value = pd.to_numeric(
                group.loc[
                    current_idx,
                    "free_cash_flow_cr",
                ],
                errors="coerce",
            )

            if pd.isna(start_value):
                continue

            if pd.isna(end_value):
                continue

            if start_value <= 0:
                continue

            if end_value < 0:
                continue

            result.loc[current_idx] = (
                (end_value / start_value) ** (1 / years) - 1
            ) * 100

    return result


# ============================================================
# REVENUE CAGR 3 YEAR
# ============================================================


def calculate_revenue_cagr_3yr(
    df: pd.DataFrame,
) -> pd.Series:
    """
    Calculate Revenue CAGR over 3 years.

    Uses sales from profit and loss.
    """

    result = pd.Series(
        np.nan,
        index=df.index,
        dtype=float,
    )

    working = df.copy()

    working["_year_num"] = (
        working["year"].astype(str).str.extract(r"(\d{4})")[0].astype(float)
    )

    working["sales"] = pd.to_numeric(
        working["sales"],
        errors="coerce",
    )

    working = working.sort_values(
        [
            "company_id",
            "_year_num",
        ]
    )

    for company_id, group in working.groupby(
        "company_id",
        sort=False,
    ):
        group = group.sort_values("_year_num")

        for current_idx in group.index:
            current_year = group.loc[
                current_idx,
                "_year_num",
            ]

            if pd.isna(current_year):
                continue

            target_year = current_year - 3

            candidates = group[group["_year_num"] == target_year]

            if candidates.empty:
                continue

            start_idx = candidates.index[-1]

            start_sales = group.loc[
                start_idx,
                "sales",
            ]

            end_sales = group.loc[
                current_idx,
                "sales",
            ]

            if pd.isna(start_sales):
                continue

            if pd.isna(end_sales):
                continue

            if start_sales <= 0:
                continue

            if end_sales < 0:
                continue

            result.loc[current_idx] = ((end_sales / start_sales) ** (1 / 3) - 1) * 100

    return result


# ============================================================
# CFO / PAT
# ============================================================


def calculate_cfo_pat_ratio(
    cfo: pd.Series,
    pat: pd.Series,
) -> pd.Series:
    """Calculate CFO / PAT."""

    cfo = pd.to_numeric(
        cfo,
        errors="coerce",
    )

    pat = pd.to_numeric(
        pat,
        errors="coerce",
    )

    result = pd.Series(
        np.nan,
        index=cfo.index,
        dtype=float,
    )

    valid = cfo.notna() & pat.notna() & (pat != 0)

    result.loc[valid] = cfo.loc[valid] / pat.loc[valid]

    return result


# ============================================================
# FCF POSITIVE FLAG
# ============================================================


def calculate_fcf_positive_flag(
    fcf: pd.Series,
) -> pd.Series:
    """Return 1 for positive FCF, otherwise 0."""

    fcf = pd.to_numeric(
        fcf,
        errors="coerce",
    )

    return fcf.gt(0).astype(float).where(fcf.notna())


# ============================================================
# DEBT DECLINING
# ============================================================


def calculate_debt_declining(
    df: pd.DataFrame,
) -> pd.Series:
    """
    True when current total debt is lower than
    the previous available year for the same company.
    """

    result = pd.Series(
        np.nan,
        index=df.index,
    )

    working = df.copy()

    working["_year_num"] = (
        working["year"].astype(str).str.extract(r"(\d{4})")[0].astype(float)
    )

    working["total_debt_cr"] = pd.to_numeric(
        working["total_debt_cr"],
        errors="coerce",
    )

    working = working.sort_values(
        [
            "company_id",
            "_year_num",
        ]
    )

    for company_id, group in working.groupby(
        "company_id",
        sort=False,
    ):
        previous_debt = None

        for idx in group.index:
            current_debt = group.loc[
                idx,
                "total_debt_cr",
            ]

            if pd.isna(current_debt):
                previous_debt = None
                continue

            if previous_debt is not None:
                result.loc[idx] = current_debt < previous_debt

            previous_debt = current_debt

    return result


# ============================================================
# COMPOSITE DATA
# ============================================================


def load_composite_data() -> pd.DataFrame:
    """
    Load, prepare and calculate Day 17 composite score.
    """

    print("\n========== DAY 17 COMPOSITE LOAD ==========")

    df = load_database_data()

    # --------------------------------------------------------
    # Derived metrics
    # --------------------------------------------------------

    df["cfo_pat_ratio"] = calculate_cfo_pat_ratio(
        df["cash_from_operations_cr"],
        df["net_profit"],
    )

    df["fcf_positive_flag"] = calculate_fcf_positive_flag(df["free_cash_flow_cr"])

    df["fcf_cagr"] = calculate_fcf_cagr(
        df,
        years=5,
    )

    # --------------------------------------------------------
    # Turnaround Watch metric
    # --------------------------------------------------------

    if "revenue_cagr_3yr" not in df.columns:
        df["revenue_cagr_3yr"] = calculate_revenue_cagr_3yr(df)

    if "debt_declining" not in df.columns:
        if "total_debt_cr" in df.columns:
            df["debt_declining"] = calculate_debt_declining(df)
        else:
            df["debt_declining"] = np.nan

    # --------------------------------------------------------
    # Composite score
    # --------------------------------------------------------

    df = calculate_composite_score(df)

    df = calculate_sector_relative_score(
        df,
        score_column="composite_raw_score",
    )

    print(f"Prepared rows         : {len(df)}")

    print(f"Raw scores available   : {df['composite_raw_score'].notna().sum()}")

    print(f"Final scores available : {df['composite_quality_score'].notna().sum()}")

    return df


# ============================================================
# MARKET DATA
# ============================================================


def add_market_data(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Add market valuation fields required by presets.

    Internal columns:
        price_to_earnings
        price_to_book
        dividend_yield_pct
    """

    result = df.copy()

    conn = sqlite3.connect(DB_PATH)

    table_names = get_table_names(conn)

    # --------------------------------------------------------
    # Find market table.
    # --------------------------------------------------------

    market_table = None

    for candidate in [
        "market_cap",
        "market_data",
        "market_metrics",
    ]:
        if candidate in table_names:
            market_table = candidate
            break

    if market_table is not None:
        market = pd.read_sql(
            f"SELECT * FROM {market_table}",
            conn,
        )

        # ----------------------------------------------------
        # Normalize common column names.
        # ----------------------------------------------------

        rename_map = {}

        if "pe_ratio" in market.columns and "price_to_earnings" not in market.columns:
            rename_map["pe_ratio"] = "price_to_earnings"

        if "pb_ratio" in market.columns and "price_to_book" not in market.columns:
            rename_map["pb_ratio"] = "price_to_book"

        market = market.rename(columns=rename_map)

        # ----------------------------------------------------
        # Identify merge keys.
        # ----------------------------------------------------

        if "company_id" in market.columns:
            useful_columns = [
                column
                for column in [
                    "company_id",
                    "year",
                    "price_to_earnings",
                    "price_to_book",
                    "dividend_yield_pct",
                ]
                if column in market.columns
            ]

            market = market[useful_columns]

            merge_keys = ["company_id"]

            if "year" in market.columns and "year" in result.columns:
                merge_keys.append("year")

            result = result.merge(
                market,
                on=merge_keys,
                how="left",
                suffixes=("", "_market"),
            )

    conn.close()

    # --------------------------------------------------------
    # Resolve duplicate market columns.
    # --------------------------------------------------------

    for column in [
        "price_to_earnings",
        "price_to_book",
        "dividend_yield_pct",
    ]:
        market_column = f"{column}_market"

        if market_column in result.columns:
            if column in result.columns:
                result[column] = result[column].fillna(result[market_column])
            else:
                result[column] = result[market_column]

            result.drop(
                columns=[market_column],
                inplace=True,
            )

    # --------------------------------------------------------
    # Guarantee required columns.
    # --------------------------------------------------------

    for column in [
        "price_to_earnings",
        "price_to_book",
        "dividend_yield_pct",
    ]:
        if column not in result.columns:
            result[column] = np.nan

    return result


# ============================================================
# CONDITION EVALUATION
# ============================================================


def evaluate_condition(
    df: pd.DataFrame,
    column: str,
    operator: str,
    threshold,
) -> pd.Series:
    """Evaluate one preset condition."""

    if column not in df.columns:
        print(f"WARNING: Missing preset column: {column}")

        return pd.Series(
            False,
            index=df.index,
        )

    values = df[column]

    # --------------------------------------------------------
    # Numeric comparison
    # --------------------------------------------------------

    if operator in {"gt", "lt"}:
        values = pd.to_numeric(
            values,
            errors="coerce",
        )

    if operator == "gt":
        return values.gt(threshold)

    if operator == "lt":
        return values.lt(threshold)

    if operator == "eq":
        if threshold is True:
            return values.astype("boolean").fillna(False).eq(True)

        if threshold is False:
            return values.astype("boolean").fillna(False).eq(False)

        numeric_values = pd.to_numeric(
            values,
            errors="coerce",
        )

        return numeric_values.eq(threshold)

    raise ValueError(f"Unsupported operator: {operator}")


# ============================================================
# PRESET FILTER
# ============================================================


def apply_preset(
    df: pd.DataFrame,
    preset_name: str,
) -> tuple[pd.DataFrame, dict]:
    """Apply all conditions for a preset."""

    result = df.copy()

    thresholds = THRESHOLDS[preset_name]

    mask = pd.Series(
        True,
        index=result.index,
        dtype=bool,
    )

    condition_results = {}

    for column, (
        operator,
        threshold,
    ) in thresholds.items():
        condition_mask = evaluate_condition(
            result,
            column,
            operator,
            threshold,
        )

        condition_results[column] = condition_mask

        mask &= condition_mask.fillna(False).astype(bool)

    filtered = result.loc[mask].copy()

    return (
        filtered,
        condition_results,
    )


# ============================================================
# LATEST YEAR
# ============================================================


def select_latest_year(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Select latest year for each company.

    IMPORTANT:
        No drop_duplicates() is used.

    Therefore legitimate multiple records
    for the same company/year remain intact.
    """

    result = df.copy()

    result["_year_num"] = (
        result["year"].astype(str).str.extract(r"(\d{4})")[0].astype(float)
    )

    latest_year = result.groupby("company_id")["_year_num"].transform("max")

    result = result.loc[result["_year_num"] == latest_year].copy()

    result.drop(
        columns=["_year_num"],
        inplace=True,
    )

    return result


# ============================================================
# EXCEL STYLES
# ============================================================

GREEN_FILL = PatternFill(
    fill_type="solid",
    fgColor="C6EFCE",
)

RED_FILL = PatternFill(
    fill_type="solid",
    fgColor="FFC7CE",
)

HEADER_FILL = PatternFill(
    fill_type="solid",
    fgColor="1F4E78",
)

WHITE_FONT = Font(
    color="FFFFFF",
    bold=True,
)

BOLD_FONT = Font(
    bold=True,
)


# ============================================================
# EXCEL FORMAT
# ============================================================


def format_sheet(
    workbook,
    sheet_name: str,
    thresholds: dict,
):
    """Format one screener sheet."""

    ws = workbook[sheet_name]

    # --------------------------------------------------------
    # Header
    # --------------------------------------------------------

    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = WHITE_FONT

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
        )

    ws.freeze_panes = "A2"

    if ws.max_row > 1:
        ws.auto_filter.ref = ws.dimensions

    # --------------------------------------------------------
    # Column map
    # --------------------------------------------------------

    column_map = {cell.value: cell.column for cell in ws[1]}

    # --------------------------------------------------------
    # Threshold formatting
    # --------------------------------------------------------

    for column, (
        operator,
        threshold,
    ) in thresholds.items():
        if column not in column_map:
            continue

        column_number = column_map[column]

        for row in range(
            2,
            ws.max_row + 1,
        ):
            cell = ws.cell(
                row=row,
                column=column_number,
            )

            value = cell.value

            if value is None:
                continue

            try:
                if operator == "gt":
                    passed = value > threshold

                elif operator == "lt":
                    passed = value < threshold

                elif operator == "eq":
                    if threshold is True:
                        passed = (
                            value is True or value == 1 or str(value).lower() == "true"
                        )

                    elif threshold is False:
                        passed = (
                            value is False
                            or value == 0
                            or str(value).lower() == "false"
                        )

                    else:
                        passed = value == threshold

                else:
                    passed = False

            except (
                TypeError,
                ValueError,
            ):
                passed = False

            cell.fill = GREEN_FILL if passed else RED_FILL

    # --------------------------------------------------------
    # Composite score bold
    # --------------------------------------------------------

    if "composite_quality_score" in column_map:
        column_number = column_map["composite_quality_score"]

        for row in range(
            2,
            ws.max_row + 1,
        ):
            ws.cell(
                row=row,
                column=column_number,
            ).font = BOLD_FONT

    # --------------------------------------------------------
    # Number formats
    # --------------------------------------------------------

    decimal_columns = [
        "return_on_equity_pct",
        "return_on_capital_employed_pct",
        "net_profit_margin_pct",
        "fcf_cagr",
        "cfo_pat_ratio",
        "revenue_cagr_5yr",
        "pat_cagr_5yr",
        "debt_to_equity",
        "interest_coverage",
        "free_cash_flow_cr",
        "cash_from_operations_cr",
        "sales",
        "capex_cr",
        "return_on_assets_pct",
        "asset_turnover",
        "earnings_per_share",
        "book_value_per_share",
        "dividend_payout_ratio_pct",
        "total_debt_cr",
        "composite_raw_score",
        "composite_quality_score",
    ]

    for column in decimal_columns:
        if column not in column_map:
            continue

        column_number = column_map[column]

        for row in range(
            2,
            ws.max_row + 1,
        ):
            ws.cell(
                row=row,
                column=column_number,
            ).number_format = "0.00"

    # --------------------------------------------------------
    # Width
    # --------------------------------------------------------

    for column_cells in ws.columns:
        max_length = 0

        column_letter = get_column_letter(column_cells[0].column)

        for cell in column_cells:
            if cell.value is not None:
                max_length = max(
                    max_length,
                    len(str(cell.value)),
                )

        ws.column_dimensions[column_letter].width = min(
            max(max_length + 2, 12),
            28,
        )


# ============================================================
# VALIDATE EXPORT COLUMNS
# ============================================================


def validate_export_columns(
    df: pd.DataFrame,
):
    """
    Make sure all 20 KPI columns exist.

    Missing columns are created as NaN so that
    every sheet has exactly the same structure.
    """

    missing = []

    for column in EXPORT_KPI_COLUMNS:
        if column not in df.columns:
            missing.append(column)

    if missing:
        print("\nWARNING: Missing export columns:")

        for column in missing:
            print(f"  - {column}")

        for column in missing:
            df[column] = np.nan

    return df


# ============================================================
# EXPORT WORKBOOK
# ============================================================


def export_screener_workbook(
    df: pd.DataFrame,
):
    """Generate screener_output.xlsx."""

    print("\n========== SCREENER EXPORT ==========")

    # --------------------------------------------------------
    # Add market data
    # --------------------------------------------------------

    df = add_market_data(df)

    # --------------------------------------------------------
    # Ensure Turnaround fields exist
    # --------------------------------------------------------

    if "revenue_cagr_3yr" not in df.columns:
        df["revenue_cagr_3yr"] = calculate_revenue_cagr_3yr(df)

    if "debt_declining" not in df.columns:
        if "total_debt_cr" in df.columns:
            df["debt_declining"] = calculate_debt_declining(df)
        else:
            df["debt_declining"] = np.nan

    # --------------------------------------------------------
    # Select latest year
    # --------------------------------------------------------

    latest = select_latest_year(df)

    print(f"Latest-year rows : {len(latest)}")

    print(f"Latest companies : {latest['company_id'].nunique()}")

    # --------------------------------------------------------
    # Validate 20 KPI columns
    # --------------------------------------------------------

    latest = validate_export_columns(latest)

    # --------------------------------------------------------
    # Validate identifiers and scores
    # --------------------------------------------------------

    required_output = [
        "company_id",
        "year",
        "broad_sector",
        "composite_raw_score",
        "composite_quality_score",
    ]

    for column in required_output:
        if column not in latest.columns:
            raise ValueError(f"Required output column missing: {column}")

    # --------------------------------------------------------
    # Global sorting
    # --------------------------------------------------------

    latest = latest.sort_values(
        by="composite_quality_score",
        ascending=False,
        na_position="last",
    )

    # --------------------------------------------------------
    # Export CSV for acceptance testing / dashboard integration
    # --------------------------------------------------------

    csv_output = latest[EXPORT_COLUMNS].copy()

    csv_output.to_csv(
        OUTPUT_DIR / "screener_output.csv",
        index=False,
        encoding="utf-8",
    )

    print(
        f"CSV exported : {OUTPUT_DIR / 'screener_output.csv'} "
        f"({len(csv_output)} rows)"
    )

    # --------------------------------------------------------
    # Create workbook
    # --------------------------------------------------------

    with pd.ExcelWriter(
        OUTPUT_FILE,
        engine="openpyxl",
    ) as writer:
        exported_sheets = 0

        for preset_name in PRESETS:
            print(f"\n--- {preset_name} ---")

            filtered, _ = apply_preset(
                latest,
                preset_name,
            )

            # ------------------------------------------------
            # Sort by composite score
            # ------------------------------------------------

            filtered = filtered.sort_values(
                by="composite_quality_score",
                ascending=False,
                na_position="last",
            )

            # ------------------------------------------------
            # Select exact output columns
            # ------------------------------------------------

            output = filtered[EXPORT_COLUMNS].copy()

            output.to_excel(
                writer,
                sheet_name=preset_name[:31],
                index=False,
            )

            print(f"Rows exported : {len(output)}")

            if not output.empty:
                print(
                    output[
                        [
                            "company_id",
                            "year",
                            "composite_quality_score",
                        ]
                    ]
                    .head(10)
                    .to_string(index=False)
                )

            exported_sheets += 1

    # --------------------------------------------------------
    # Format workbook
    # --------------------------------------------------------

    workbook = load_workbook(OUTPUT_FILE)

    for preset_name in PRESETS:
        sheet_name = preset_name[:31]

        if sheet_name not in workbook.sheetnames:
            continue

        format_sheet(
            workbook,
            sheet_name,
            THRESHOLDS[preset_name],
        )

    workbook.save(OUTPUT_FILE)

    print("\n========== EXPORT COMPLETE ==========")

    print(f"Workbook : {OUTPUT_FILE}")

    print(f"Sheets   : {exported_sheets}")

    print(f"KPIs per sheet : {len(EXPORT_KPI_COLUMNS)}")

    print(f"Total columns per sheet : {len(EXPORT_COLUMNS)}")

    return OUTPUT_FILE


# ============================================================
# MAIN
# ============================================================


def main():

    print("Starting Day 17 screener export...")

    print(f"Database: {DB_PATH}")

    # --------------------------------------------------------
    # Check DB
    # --------------------------------------------------------

    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")

    # --------------------------------------------------------
    # Load composite data
    # --------------------------------------------------------

    df = load_composite_data()

    # --------------------------------------------------------
    # Export workbook
    # --------------------------------------------------------

    output_file = export_screener_workbook(df)

    print("\nScreener workbook generated successfully.")

    print(f"Output: {output_file}")


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()
