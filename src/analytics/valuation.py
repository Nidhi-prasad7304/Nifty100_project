import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "data" / "db" / "nifty100.db"
OUTPUT_DIR = BASE_DIR / "output"

OUTPUT_DIR.mkdir(exist_ok=True)


# ---------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------


def get_connection():
    return sqlite3.connect(DB_PATH)


# ---------------------------------------------------------------------
# Load latest valuation data
# ---------------------------------------------------------------------


def load_latest_valuation_data():
    """
    Load the latest available market valuation and financial data
    for each company.
    """

    conn = get_connection()

    try:
        query = """
            WITH latest_market AS (
                SELECT
                    mc.*,
                    ROW_NUMBER() OVER (
                        PARTITION BY mc.company_id
                        ORDER BY CAST(substr(mc.year, -4) AS INTEGER) DESC,
                                 mc.rowid DESC
                    ) AS rn
                FROM market_cap mc
            ),

            latest_ratios AS (
                SELECT
                    fr.*,
                    ROW_NUMBER() OVER (
                        PARTITION BY fr.company_id
                        ORDER BY CAST(substr(fr.year, -4) AS INTEGER) DESC,
                                 fr.rowid DESC
                    ) AS rn
                FROM financial_ratios fr
            )

            SELECT
                c.id AS company_id,
                c.company_name,

                s.broad_sector AS sector,

                mc.year,

                mc.market_cap_crore,
                mc.pe_ratio,
                mc.pb_ratio,
                mc.ev_ebitda,

                fr.free_cash_flow_cr,
                fr.revenue_cagr_5yr

            FROM latest_market mc

            LEFT JOIN latest_ratios fr
                ON mc.company_id = fr.company_id
                AND fr.rn = 1

            LEFT JOIN companies c
                ON mc.company_id = c.id

            LEFT JOIN sectors s
                ON mc.company_id = s.company_id

            WHERE mc.rn = 1

            ORDER BY c.company_name
        """

        return pd.read_sql_query(query, conn)

    finally:
        conn.close()


# ---------------------------------------------------------------------
# Calculate 5-year median P/E
# ---------------------------------------------------------------------


def calculate_5yr_median_pe():
    """
    Calculate the median P/E for each company using the
    available historical market_cap data.

    Invalid/non-positive P/E values are ignored.
    """

    conn = get_connection()

    try:
        query = """
            SELECT
                company_id,
                pe_ratio,
                year

            FROM market_cap

            WHERE pe_ratio IS NOT NULL
              AND pe_ratio > 0
        """

        df = pd.read_sql_query(query, conn)

    finally:
        conn.close()

    if df.empty:
        return pd.DataFrame(
            columns=[
                "company_id",
                "5yr_median_PE",
            ]
        )

    df["pe_ratio"] = pd.to_numeric(df["pe_ratio"], errors="coerce")

    df["year_num"] = pd.to_numeric(df["year"].astype(str).str[-4:], errors="coerce")

    df = df.dropna(subset=["company_id", "pe_ratio", "year_num"])

    # Keep the latest five available years for each company.
    df = (
        df.sort_values(["company_id", "year_num"], ascending=[True, False])
        .groupby("company_id", as_index=False)
        .head(5)
    )

    median_df = (
        df.groupby("company_id", as_index=False)["pe_ratio"]
        .median()
        .rename(columns={"pe_ratio": "5yr_median_PE"})
    )

    return median_df


# ---------------------------------------------------------------------
# Calculate FCF yield
# ---------------------------------------------------------------------


def calculate_fcf_yield(df):
    """
    FCF Yield = FCF / Market Cap × 100
    """

    df["FCF_yield_pct"] = np.where(
        (df["market_cap_crore"].notna())
        & (df["market_cap_crore"] != 0)
        & (df["free_cash_flow_cr"].notna()),
        (df["free_cash_flow_cr"] / df["market_cap_crore"]) * 100,
        np.nan,
    )

    return df


# ---------------------------------------------------------------------
# Sector median P/E
# ---------------------------------------------------------------------


def calculate_sector_median_pe(df):
    """
    Calculate the latest-year median P/E for each broad sector.

    Only positive P/E values are included in the median.
    """

    valid_pe = df[
        df["pe_ratio"].notna() & (df["pe_ratio"] > 0) & df["sector"].notna()
    ].copy()

    if valid_pe.empty:
        df["sector_median_pe"] = np.nan
        return df

    sector_medians = (
        valid_pe.groupby("sector")["pe_ratio"].median().rename("sector_median_pe")
    )

    df = df.merge(sector_medians, left_on="sector", right_index=True, how="left")

    return df


# ---------------------------------------------------------------------
# P/E vs sector median
# ---------------------------------------------------------------------


def calculate_pe_vs_sector_median(df):
    """
    Calculate P/E difference from sector median.

    Formula:

        ((Company P/E / Sector Median P/E) - 1) × 100
    """

    df["PE_vs_sector_median_pct"] = np.where(
        (df["pe_ratio"].notna())
        & (df["pe_ratio"] > 0)
        & (df["sector_median_pe"].notna())
        & (df["sector_median_pe"] > 0),
        ((df["pe_ratio"] / df["sector_median_pe"]) - 1) * 100,
        np.nan,
    )

    return df


# ---------------------------------------------------------------------
# Valuation flags
# ---------------------------------------------------------------------


def apply_valuation_flags(df):
    """
    Apply valuation classification:

        P/E > sector median × 1.5
            -> Caution

        P/E < sector median × 0.7
            -> Discount

        Otherwise
            -> Fair

    Companies without valid P/E or sector median are marked Fair
    because there is insufficient data for an over/under-valuation
    signal.
    """

    def classify(row):

        pe = row["pe_ratio"]
        median = row["sector_median_pe"]

        if pd.isna(pe) or pe <= 0 or pd.isna(median) or median <= 0:
            return "Fair"

        if pe > median * 1.5:
            return "Caution"

        if pe < median * 0.7:
            return "Discount"

        return "Fair"

    df["flag"] = df.apply(classify, axis=1)

    return df


# ---------------------------------------------------------------------
# Build valuation summary
# ---------------------------------------------------------------------


def build_valuation_summary():

    print("=" * 70)
    print("NIFTY 100 VALUATION ANALYSIS")
    print("=" * 70)

    df = load_latest_valuation_data()

    print(f"Latest valuation records: {len(df)}")
    print(f"Unique companies: {df['company_id'].nunique()}")

    # -------------------------------------------------------------
    # FCF Yield
    # -------------------------------------------------------------

    df = calculate_fcf_yield(df)

    # -------------------------------------------------------------
    # 5-year median P/E
    # -------------------------------------------------------------

    median_pe = calculate_5yr_median_pe()

    df = df.merge(median_pe, on="company_id", how="left")

    # -------------------------------------------------------------
    # Sector median P/E
    # -------------------------------------------------------------

    df = calculate_sector_median_pe(df)

    # -------------------------------------------------------------
    # P/E relative to sector
    # -------------------------------------------------------------

    df = calculate_pe_vs_sector_median(df)

    # -------------------------------------------------------------
    # Valuation flag
    # -------------------------------------------------------------

    df = apply_valuation_flags(df)

    # -------------------------------------------------------------
    # Rename columns
    # -------------------------------------------------------------

    output = df[
        [
            "company_id",
            "company_name",
            "sector",
            "pe_ratio",
            "pb_ratio",
            "ev_ebitda",
            "FCF_yield_pct",
            "5yr_median_PE",
            "PE_vs_sector_median_pct",
            "flag",
        ]
    ].copy()

    output = output.rename(
        columns={
            "pe_ratio": "P/E",
            "pb_ratio": "P/B",
            "ev_ebitda": "EV/EBITDA",
        }
    )

    # -------------------------------------------------------------
    # Sort by company name
    # -------------------------------------------------------------

    output = output.sort_values("company_name").reset_index(drop=True)

    return output


# ---------------------------------------------------------------------
# Export files
# ---------------------------------------------------------------------


def export_valuation():

    valuation = build_valuation_summary()

    # -------------------------------------------------------------
    # Excel summary
    # -------------------------------------------------------------

    excel_path = OUTPUT_DIR / "valuation_summary.xlsx"

    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        valuation.to_excel(writer, sheet_name="Valuation Summary", index=False)

    # -------------------------------------------------------------
    # Flagged companies
    # -------------------------------------------------------------

    flags = valuation[valuation["flag"].isin(["Caution", "Discount"])].copy()

    csv_path = OUTPUT_DIR / "valuation_flags.csv"

    flags.to_csv(csv_path, index=False)

    # -------------------------------------------------------------
    # Console summary
    # -------------------------------------------------------------

    print()
    print("Valuation Summary")
    print("-" * 40)

    print(f"Total companies: {len(valuation)}")

    print(f"Caution: {(valuation['flag'] == 'Caution').sum()}")

    print(f"Discount: {(valuation['flag'] == 'Discount').sum()}")

    print(f"Fair: {(valuation['flag'] == 'Fair').sum()}")

    print()
    print(f"Excel: {excel_path}")
    print(f"CSV:   {csv_path}")

    return valuation


# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------

if __name__ == "__main__":
    export_valuation()
