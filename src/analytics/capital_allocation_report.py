"""
Day 32 — Capital Allocation Report

Implements:
    - Verify output/capital_allocation.csv covers all 92 companies
      across every numeric year available in the cash-flow source.
    - Validate company/year uniqueness in the Sprint 2 output.
    - Do NOT modify Sprint 2 capital allocation data.
    - Do NOT deduplicate or modify previous-sprint cash-flow data.
    - Validate the 8 documented capital-allocation patterns.
    - Generate latest-year distribution summary.
    - Add latest-year capital allocation pattern to
      output/cashflow_intelligence.xlsx WITHOUT rewriting existing data.
    - Detect year-over-year capital allocation pattern changes.
    - Save output/pattern_changes.csv.

Outputs:
    output/cashflow_intelligence.xlsx
        Existing workbook preserved and updated with:
            - capital_allocation column
            - Pattern Distribution sheet

    output/pattern_changes.csv

    output/capital_allocation_distribution.csv
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

# =====================================================================
# PATHS
# =====================================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DB_PATH = PROJECT_ROOT / "data" / "db" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"

CAPITAL_FILE = OUTPUT_DIR / "capital_allocation.csv"
INTELLIGENCE_FILE = OUTPUT_DIR / "cashflow_intelligence.xlsx"

PATTERN_CHANGES_FILE = OUTPUT_DIR / "pattern_changes.csv"
DISTRIBUTION_FILE = OUTPUT_DIR / "capital_allocation_distribution.csv"


# =====================================================================
# DOCUMENTED 8 PATTERNS
# =====================================================================

EXPECTED_PATTERNS = {
    "Reinvestor",
    "Shareholder Returns",
    "Liquidating Assets",
    "Distress Signal",
    "Growth Funded by Debt",
    "Cash Accumulator",
    "Pre-Revenue",
    "Mixed",
}


# =====================================================================
# HELPERS
# =====================================================================


def normalize_company_id(series: pd.Series) -> pd.Series:
    """
    Normalize company identifiers without changing their meaning.
    """
    return series.astype(str).str.strip().str.upper()


def numeric_year(series: pd.Series) -> pd.Series:
    """
    Convert year values to numeric years.

    Non-numeric values such as TTM are excluded from
    annual historical coverage checks.
    """
    return pd.to_numeric(series, errors="coerce")


# =====================================================================
# LOAD EXPECTED UNIVERSE
# =====================================================================


def load_expected_universe() -> tuple[set[str], pd.DataFrame]:
    """
    Load the 92-company universe and unique annual company/year
    coverage from the existing cash-flow database.

    IMPORTANT:
        Existing cash-flow rows are NOT modified or deduplicated.
        Only unique company/year pairs are used for coverage validation.
    """

    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")

    with sqlite3.connect(DB_PATH) as conn:
        companies = pd.read_sql_query(
            """
            SELECT id AS company_id
            FROM companies
            WHERE id IS NOT NULL
            """,
            conn,
        )

        source = pd.read_sql_query(
            """
            SELECT
                company_id,
                year
            FROM cashflow
            WHERE company_id IS NOT NULL
              AND year IS NOT NULL
            """,
            conn,
        )

    companies["company_id"] = normalize_company_id(companies["company_id"])

    source["company_id"] = normalize_company_id(source["company_id"])

    source["year_num"] = numeric_year(source["year"])

    # Keep annual numeric years only.
    source = source[source["year_num"].notna()].copy()

    source["year_num"] = source["year_num"].astype(int)

    # IMPORTANT:
    # This does NOT change the database.
    # It only creates a unique coverage reference for validation.
    expected_company_years = (
        source[["company_id", "year_num"]].drop_duplicates().reset_index(drop=True)
    )

    expected_companies = set(companies["company_id"])

    return expected_companies, expected_company_years


# =====================================================================
# LOAD CAPITAL ALLOCATION
# =====================================================================


def load_capital_allocation() -> pd.DataFrame:
    """
    Load Sprint 2 capital allocation output as READ-ONLY input.

    Day 32 does not recalculate or modify Sprint 2 patterns.
    """

    if not CAPITAL_FILE.exists():
        raise FileNotFoundError(f"Required Sprint 2 file not found: {CAPITAL_FILE}")

    df = pd.read_csv(CAPITAL_FILE)

    required = {
        "company_id",
        "year",
        "pattern_label",
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"capital_allocation.csv is missing columns: {sorted(missing)}"
        )

    df["company_id"] = normalize_company_id(df["company_id"])

    df["year_num"] = numeric_year(df["year"])

    if df["year_num"].isna().any():
        bad = (
            df.loc[
                df["year_num"].isna(),
                "year",
            ]
            .unique()
            .tolist()
        )

        raise ValueError(
            f"capital_allocation.csv contains invalid/non-numeric years: {bad}"
        )

    df["year_num"] = df["year_num"].astype(int)

    df["pattern_label"] = df["pattern_label"].astype(str).str.strip()

    return df


# =====================================================================
# VALIDATE CAPITAL ALLOCATION
# =====================================================================


def validate_capital_allocation(
    capital_df: pd.DataFrame,
    expected_companies: set[str],
    expected_company_years: pd.DataFrame,
) -> None:

    print("\n" + "=" * 70)
    print("DAY 32 CAPITAL ALLOCATION SOURCE VALIDATION")
    print("=" * 70)

    generated_companies = set(capital_df["company_id"])

    missing_companies = expected_companies - generated_companies

    extra_companies = generated_companies - expected_companies

    # -------------------------------------------------------------
    # Company validation
    # -------------------------------------------------------------

    if missing_companies:
        raise ValueError(
            "Companies missing from capital_allocation.csv: "
            f"{sorted(missing_companies)}"
        )

    if extra_companies:
        raise ValueError(
            f"Unexpected companies in capital_allocation.csv: {sorted(extra_companies)}"
        )

    # -------------------------------------------------------------
    # Company/year coverage
    # -------------------------------------------------------------

    expected_pairs = set(
        zip(
            expected_company_years["company_id"],
            expected_company_years["year_num"],
        )
    )

    actual_pairs = set(
        zip(
            capital_df["company_id"],
            capital_df["year_num"],
        )
    )

    missing_pairs = expected_pairs - actual_pairs

    extra_pairs = actual_pairs - expected_pairs

    # -------------------------------------------------------------
    # Duplicate validation
    #
    # Sprint 2 output MUST contain one pattern per company/year.
    # This does NOT modify the file.
    # -------------------------------------------------------------

    duplicates = capital_df[
        capital_df.duplicated(
            subset=[
                "company_id",
                "year_num",
            ],
            keep=False,
        )
    ]

    # -------------------------------------------------------------
    # Pattern validation
    # -------------------------------------------------------------

    invalid_patterns = capital_df[~capital_df["pattern_label"].isin(EXPECTED_PATTERNS)]

    print(f"Expected companies              : {len(expected_companies)}")

    print(f"Companies in capital allocation  : {len(generated_companies)}")

    print(f"Expected unique company-year pairs: {len(expected_pairs)}")

    print(f"Actual unique company-year pairs  : {len(actual_pairs)}")

    print(f"Missing company-year pairs       : {len(missing_pairs)}")

    print(f"Extra company-year pairs         : {len(extra_pairs)}")

    print(f"Duplicate company-year rows      : {len(duplicates)}")

    print(f"Invalid pattern labels           : {len(invalid_patterns)}")

    # -------------------------------------------------------------
    # Fail if Sprint 2 output itself has duplicate company/year
    # -------------------------------------------------------------

    if not duplicates.empty:
        print("\nDuplicate rows found in capital_allocation.csv:")

        print(
            duplicates[
                [
                    "company_id",
                    "year",
                    "pattern_label",
                ]
            ]
            .head(20)
            .to_string(index=False)
        )

        raise ValueError(
            "Duplicate (company_id, year) rows found in "
            "capital_allocation.csv. "
            "Previous Sprint data was NOT modified."
        )

    if missing_pairs:
        sample = sorted(missing_pairs)[:20]

        raise ValueError(f"Missing company-year records. Sample: {sample}")

    if extra_pairs:
        sample = sorted(extra_pairs)[:20]

        raise ValueError(f"Extra company-year records. Sample: {sample}")

    if not invalid_patterns.empty:
        print("\nInvalid pattern labels:")

        print(invalid_patterns["pattern_label"].value_counts().to_string())

        raise ValueError("Unexpected capital allocation pattern labels found.")

    print("\n✓ Company universe validation PASSED")
    print("✓ Unique company-year coverage validation PASSED")
    print("✓ Sprint 2 uniqueness validation PASSED")
    print("✓ Pattern label validation PASSED")

    print("\nNOTE: Existing cash-flow duplicate business records were NOT modified.")


# =====================================================================
# LATEST YEAR
# =====================================================================


def get_latest_patterns(
    capital_df: pd.DataFrame,
) -> tuple[int, pd.DataFrame]:

    latest_year = int(capital_df["year_num"].max())

    latest = capital_df[capital_df["year_num"] == latest_year][
        [
            "company_id",
            "year_num",
            "pattern_label",
        ]
    ].copy()

    # Defensive validation.
    if latest["company_id"].duplicated().any():
        duplicates = latest[latest["company_id"].duplicated(keep=False)]

        raise ValueError(
            "Multiple latest-year patterns found for "
            "company(s): "
            f"{duplicates['company_id'].unique().tolist()}"
        )

    return latest_year, latest


# =====================================================================
# DISTRIBUTION
# =====================================================================


def generate_distribution(
    capital_df: pd.DataFrame,
) -> tuple[int, pd.DataFrame]:

    latest_year, latest = get_latest_patterns(capital_df)

    counts = (
        latest["pattern_label"]
        .value_counts()
        .reindex(
            sorted(EXPECTED_PATTERNS),
            fill_value=0,
        )
        .astype(int)
    )

    distribution = pd.DataFrame(
        {
            "pattern_label": counts.index,
            "company_count": counts.values,
        }
    )

    distribution["percentage"] = (
        distribution["company_count"] / len(latest) * 100
    ).round(2)

    distribution["year"] = latest_year

    return latest_year, distribution


# =====================================================================
# UPDATE EXCEL WITHOUT REWRITING PREVIOUS DATA
# =====================================================================


def update_cashflow_intelligence(
    latest_patterns: pd.DataFrame,
) -> None:
    """
    Update the existing workbook IN PLACE.

    IMPORTANT:
        - Existing sheets are preserved.
        - Existing rows are preserved.
        - Existing columns are preserved.
        - Existing values are preserved.
        - Existing formatting is preserved as far as openpyxl supports.
        - Only capital_allocation is added/replaced.
    """

    if not INTELLIGENCE_FILE.exists():
        raise FileNotFoundError(f"Day 31 workbook not found: {INTELLIGENCE_FILE}")

    wb = load_workbook(INTELLIGENCE_FILE)

    if not wb.sheetnames:
        raise ValueError("cashflow_intelligence.xlsx contains no worksheets.")

    sheet_name = wb.sheetnames[0]

    ws = wb[sheet_name]

    # -------------------------------------------------------------
    # Find company_id column
    # -------------------------------------------------------------

    headers = {
        str(cell.value).strip(): cell.column for cell in ws[1] if cell.value is not None
    }

    if "company_id" not in headers:
        raise ValueError(
            "cashflow_intelligence.xlsx does not contain company_id in the first row."
        )

    company_col = headers["company_id"]

    # -------------------------------------------------------------
    # Find existing capital_allocation column
    # -------------------------------------------------------------

    if "capital_allocation" in headers:
        capital_col = headers["capital_allocation"]

    else:
        capital_col = ws.max_column + 1

        ws.cell(
            row=1,
            column=capital_col,
            value="capital_allocation",
        )

    # -------------------------------------------------------------
    # Build lookup from Sprint 2 data.
    #
    # This is read-only.
    # -------------------------------------------------------------

    pattern_lookup = dict(
        zip(
            latest_patterns["company_id"],
            latest_patterns["pattern_label"],
        )
    )

    # -------------------------------------------------------------
    # Update ONLY the new capital allocation cells.
    # -------------------------------------------------------------

    seen_companies = set()

    for row in range(2, ws.max_row + 1):
        raw_company = ws.cell(
            row=row,
            column=company_col,
        ).value

        if raw_company is None:
            continue

        company_id = str(raw_company).strip().upper()

        seen_companies.add(company_id)

        if company_id not in pattern_lookup:
            raise ValueError(
                "Company in cashflow_intelligence.xlsx "
                "does not have a latest-year capital "
                f"allocation pattern: {company_id}"
            )

        ws.cell(
            row=row,
            column=capital_col,
            value=pattern_lookup[company_id],
        )

    # -------------------------------------------------------------
    # Validate workbook company coverage.
    # -------------------------------------------------------------

    expected_companies = set(latest_patterns["company_id"])

    missing = expected_companies - seen_companies

    extra = seen_companies - expected_companies

    if missing:
        raise ValueError(
            f"Companies missing from cashflow_intelligence.xlsx: {sorted(missing)}"
        )

    if extra:
        raise ValueError(
            f"Unexpected companies found in cashflow_intelligence.xlsx: {sorted(extra)}"
        )

    # -------------------------------------------------------------
    # Save existing workbook.
    #
    # No mode='w' pandas writer is used.
    # Existing sheets remain intact.
    # -------------------------------------------------------------

    wb.save(INTELLIGENCE_FILE)


# =====================================================================
# PATTERN DISTRIBUTION SHEET
# =====================================================================


def append_distribution_sheet(
    distribution: pd.DataFrame,
) -> None:

    wb = load_workbook(INTELLIGENCE_FILE)

    sheet_name = "Pattern Distribution"

    # Only replace the Day 32 generated sheet.
    # Other previous-sprint sheets remain untouched.
    if sheet_name in wb.sheetnames:
        del wb[sheet_name]

    ws = wb.create_sheet(sheet_name)

    ws.append(
        [
            "year",
            "pattern_label",
            "company_count",
            "percentage",
        ]
    )

    for row in distribution.itertuples(index=False):
        ws.append(
            [
                int(row.year),
                row.pattern_label,
                int(row.company_count),
                float(row.percentage),
            ]
        )

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    # Reasonable widths for the newly-created sheet.
    widths = {
        "A": 12,
        "B": 28,
        "C": 18,
        "D": 15,
    }

    for column, width in widths.items():
        ws.column_dimensions[column].width = width

    wb.save(INTELLIGENCE_FILE)


# =====================================================================
# YEAR-OVER-YEAR PATTERN CHANGES
# =====================================================================


def generate_pattern_changes(
    capital_df: pd.DataFrame,
) -> pd.DataFrame:

    changes = []

    for company_id, company_df in capital_df.groupby(
        "company_id",
        sort=True,
    ):
        company_df = (
            company_df[
                [
                    "company_id",
                    "year_num",
                    "pattern_label",
                ]
            ]
            .sort_values("year_num")
            .drop_duplicates(
                "year_num",
                keep="last",
            )
            .reset_index(drop=True)
        )

        for i in range(
            1,
            len(company_df),
        ):
            previous = company_df.iloc[i - 1]

            current = company_df.iloc[i]

            if previous["pattern_label"] == current["pattern_label"]:
                continue

            changes.append(
                {
                    "company_id": company_id,
                    "year": int(current["year_num"]),
                    "previous_year": int(previous["year_num"]),
                    "previous_pattern": previous["pattern_label"],
                    "current_pattern": current["pattern_label"],
                    "change_description": (
                        f"{previous['pattern_label']} -> {current['pattern_label']}"
                    ),
                }
            )

    columns = [
        "company_id",
        "year",
        "previous_year",
        "previous_pattern",
        "current_pattern",
        "change_description",
    ]

    return pd.DataFrame(
        changes,
        columns=columns,
    )


# =====================================================================
# PRINT DISTRIBUTION
# =====================================================================


def print_distribution(
    latest_year: int,
    distribution: pd.DataFrame,
) -> None:

    print("\n" + "=" * 70)
    print("DAY 32 LATEST-YEAR CAPITAL ALLOCATION DISTRIBUTION")
    print("=" * 70)

    print(f"Latest annual year: {latest_year}")

    print(
        distribution[
            [
                "pattern_label",
                "company_count",
                "percentage",
            ]
        ].to_string(index=False)
    )

    print(f"\nTotal companies represented: {int(distribution['company_count'].sum())}")


# =====================================================================
# PRINT CHANGES
# =====================================================================


def print_pattern_changes(
    changes: pd.DataFrame,
) -> None:

    print("\n" + "=" * 70)
    print("DAY 32 YEAR-OVER-YEAR PATTERN CHANGES")
    print("=" * 70)

    print(f"Pattern changes detected: {len(changes)}")

    if changes.empty:
        print("No year-over-year capital allocation pattern changes found.")

    else:
        print(
            changes[
                [
                    "company_id",
                    "year",
                    "previous_pattern",
                    "current_pattern",
                ]
            ]
            .head(30)
            .to_string(index=False)
        )

        if len(changes) > 30:
            print(
                f"... {len(changes) - 30} additional "
                f"changes saved to "
                f"{PATTERN_CHANGES_FILE}"
            )


# =====================================================================
# FINAL VALIDATION
# =====================================================================


def validate_day32_outputs(
    capital_df: pd.DataFrame,
    latest_patterns: pd.DataFrame,
    distribution: pd.DataFrame,
    changes: pd.DataFrame,
) -> None:

    expected_companies = set(capital_df["company_id"])

    latest_companies = set(latest_patterns["company_id"])

    # -------------------------------------------------------------
    # Latest year coverage
    # -------------------------------------------------------------

    if expected_companies != latest_companies:
        missing = expected_companies - latest_companies

        extra = latest_companies - expected_companies

        raise ValueError(
            "Latest pattern coverage mismatch. "
            f"Missing={sorted(missing)}, "
            f"Extra={sorted(extra)}"
        )

    if len(latest_patterns) != len(expected_companies):
        raise ValueError("Latest-year pattern output contains duplicate company rows.")

    # -------------------------------------------------------------
    # Distribution
    # -------------------------------------------------------------

    if set(distribution["pattern_label"]) != EXPECTED_PATTERNS:
        raise ValueError(
            "Distribution summary does not contain all 8 documented patterns."
        )

    if int(distribution["company_count"].sum()) != len(expected_companies):
        raise ValueError(
            "Latest-year distribution does not total the company universe."
        )

    # -------------------------------------------------------------
    # Pattern changes
    # -------------------------------------------------------------

    if not changes.empty:
        if changes.duplicated(
            subset=[
                "company_id",
                "year",
            ],
            keep=False,
        ).any():
            raise ValueError("Duplicate company-year pattern changes found.")

        if (changes["previous_pattern"] == changes["current_pattern"]).any():
            raise ValueError("pattern_changes.csv contains an unchanged pattern.")

    # -------------------------------------------------------------
    # Workbook validation
    # -------------------------------------------------------------

    wb = load_workbook(
        INTELLIGENCE_FILE,
        read_only=True,
        data_only=False,
    )

    if not wb.sheetnames:
        raise ValueError("cashflow_intelligence.xlsx contains no worksheets.")

    main_ws = wb[wb.sheetnames[0]]

    headers = [cell.value for cell in main_ws[1]]

    if "capital_allocation" not in headers:
        raise ValueError(
            "capital_allocation column was not added to cashflow_intelligence.xlsx."
        )

    if "Pattern Distribution" not in wb.sheetnames:
        raise ValueError(
            "Pattern Distribution sheet missing from cashflow_intelligence.xlsx."
        )

    # Count data rows.
    main_rows = max(
        main_ws.max_row - 1,
        0,
    )

    if main_rows != len(expected_companies):
        raise ValueError(
            "cashflow_intelligence.xlsx company "
            "count changed unexpectedly. "
            f"Expected {len(expected_companies)}, "
            f"found {main_rows}."
        )

    wb.close()

    # -------------------------------------------------------------
    # Final acceptance
    # -------------------------------------------------------------

    print("\n" + "=" * 70)
    print("DAY 32 ACCEPTANCE VALIDATION")
    print("=" * 70)

    print(f"Companies in Sprint 2 source : {len(expected_companies)}")

    print(f"Latest-year companies        : {len(latest_patterns)}")

    print(f"Distribution patterns        : {len(distribution)}")

    print(f"Pattern changes              : {len(changes)}")

    print("Capital column in Excel      : YES")

    print("Distribution sheet in Excel : YES")

    print("\n✓ 92-company universe validation PASSED")
    print("✓ All company-year coverage validation PASSED")
    print("✓ Sprint 2 data preserved")
    print("✓ Existing cash-flow data preserved")
    print("✓ Latest-year distribution validation PASSED")
    print("✓ Excel capital allocation column validation PASSED")
    print("✓ Pattern change validation PASSED")
    print("✓ Day 32 acceptance criteria PASSED")


# =====================================================================
# MAIN
# =====================================================================


def main() -> None:

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("=" * 70)
    print("DAY 32 — CAPITAL ALLOCATION REPORT")
    print("=" * 70)

    print(f"Database : {DB_PATH}")

    print(f"Source   : {CAPITAL_FILE}")

    print(f"Excel    : {INTELLIGENCE_FILE}")

    print(f"Changes  : {PATTERN_CHANGES_FILE}")

    # -------------------------------------------------------------
    # Load expected coverage
    # -------------------------------------------------------------

    print("\nLoading source coverage...")

    (
        expected_companies,
        expected_company_years,
    ) = load_expected_universe()

    print(f"Expected company universe: {len(expected_companies)}")

    if len(expected_companies) != 92:
        raise ValueError(f"Expected 92 companies, found {len(expected_companies)}.")

    # -------------------------------------------------------------
    # Load Sprint 2 output
    # -------------------------------------------------------------

    print("\nLoading capital allocation...")

    capital_df = load_capital_allocation()

    print(f"Capital allocation rows: {len(capital_df)}")

    print(
        "Capital allocation years: "
        f"{capital_df['year_num'].min()} - "
        f"{capital_df['year_num'].max()}"
    )

    # -------------------------------------------------------------
    # Validate
    # -------------------------------------------------------------

    validate_capital_allocation(
        capital_df,
        expected_companies,
        expected_company_years,
    )

    # -------------------------------------------------------------
    # Distribution
    # -------------------------------------------------------------

    print("\nGenerating latest-year distribution...")

    (
        latest_year,
        distribution,
    ) = generate_distribution(capital_df)

    distribution.to_csv(
        DISTRIBUTION_FILE,
        index=False,
    )

    print_distribution(
        latest_year,
        distribution,
    )

    print(f"\nSaved distribution: {DISTRIBUTION_FILE}")

    # -------------------------------------------------------------
    # Update existing workbook IN PLACE
    # -------------------------------------------------------------

    print("\nUpdating cash-flow intelligence workbook...")

    _, latest_patterns = get_latest_patterns(capital_df)

    update_cashflow_intelligence(latest_patterns)

    append_distribution_sheet(distribution)

    print(
        f"Updated Excel without rewriting previous-sprint sheets: {INTELLIGENCE_FILE}"
    )

    # -------------------------------------------------------------
    # Pattern changes
    # -------------------------------------------------------------

    print("\nDetecting year-over-year pattern changes...")

    changes = generate_pattern_changes(capital_df)

    changes.to_csv(
        PATTERN_CHANGES_FILE,
        index=False,
    )

    print_pattern_changes(changes)

    print(f"\nSaved pattern changes: {PATTERN_CHANGES_FILE}")

    # -------------------------------------------------------------
    # Final validation
    # -------------------------------------------------------------

    validate_day32_outputs(
        capital_df,
        latest_patterns,
        distribution,
        changes,
    )

    print("\n" + "=" * 70)
    print("DAY 32 COMPLETED SUCCESSFULLY")
    print("=" * 70)


if __name__ == "__main__":
    main()
