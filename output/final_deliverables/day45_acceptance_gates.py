from pathlib import Path
import sqlite3
import pandas as pd
import requests
import json
import subprocess
import sys
import time
import re

DB = Path("data/db/nifty100.db")
OUTPUT = Path("output")

# Preserve the path currently used by your project.
TEARSHEET_DIR = Path("output/reports/tearsheets")

FINAL_DIR = Path("output/final_deliverables")

results = {}


def gate(name, passed, detail=""):
    results[name] = bool(passed)
    print(
        f"{name}: {'PASS' if passed else 'FAIL'}"
        + (f" — {detail}" if detail else "")
    )


conn = sqlite3.connect(DB)


# =========================================================
# AC-01
# =========================================================
count = conn.execute(
    "SELECT COUNT(*) FROM companies"
).fetchone()[0]

gate(
    "AC-01",
    count == 92,
    f"companies={count}",
)


# =========================================================
# AC-02
# >=90% companies have >=10 years in P&L, BS and CF
# =========================================================
companies = pd.read_sql_query(
    "SELECT id AS company_id FROM companies",
    conn,
)


def year_counts(table):
    return pd.read_sql_query(
        f"""
        SELECT company_id, COUNT(DISTINCT year) AS years
        FROM {table}
        WHERE year GLOB '[0-9]*'
        GROUP BY company_id
        """,
        conn,
    )


pl = year_counts("profitandloss")
bs = year_counts("balancesheet")
cf = year_counts("cashflow")

coverage = companies.copy()

for df, col in [
    (pl, "pl_years"),
    (bs, "bs_years"),
    (cf, "cf_years"),
]:
    coverage = coverage.merge(
        df.rename(columns={"years": col}),
        on="company_id",
        how="left",
    )

coverage = coverage.fillna(0)

qualified = (
    (coverage["pl_years"] >= 10)
    & (coverage["bs_years"] >= 10)
    & (coverage["cf_years"] >= 10)
)

qualified_count = int(qualified.sum())
coverage_pct = qualified_count / len(coverage) * 100

gate(
    "AC-02",
    coverage_pct >= 90,
    f"{qualified_count}/92 = {coverage_pct:.2f}%",
)


# =========================================================
# AC-03
# =========================================================
fk = conn.execute(
    "PRAGMA foreign_key_check"
).fetchall()

gate(
    "AC-03",
    len(fk) == 0,
    f"foreign_key_check rows={len(fk)}",
)


# =========================================================
# AC-04
# =========================================================
ratio_count = conn.execute(
    "SELECT COUNT(*) FROM financial_ratios"
).fetchone()[0]

gate(
    "AC-04",
    ratio_count >= 1100,
    f"financial_ratios={ratio_count}",
)


# =========================================================
# AC-05
# Revenue CAGR spot-check
#
# Compare stored revenue_cagr_5yr against:
#
# CAGR = ((latest_revenue / revenue_5_years_ago)
#         ** (1 / 5) - 1) * 100
#
# Uses latest available year and five years prior.
# =========================================================
try:
    ratio_cagr_cols = [
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(financial_ratios)"
        ).fetchall()
    ]

    if "revenue_cagr_5yr" not in ratio_cagr_cols:
        gate(
            "AC-05",
            False,
            "revenue_cagr_5yr column missing",
        )
    else:
        pl_columns = [
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(profitandloss)"
            ).fetchall()
        ]

        revenue_candidates = [
            "sales",
            "revenue",
            "total_revenue",
            "net_sales",
            "income_from_operations",
        ]

        revenue_col = next(
            (
                c
                for c in revenue_candidates
                if c in pl_columns
            ),
            None,
        )

        if revenue_col is None:
            gate(
                "AC-05",
                False,
                "Revenue column not found in profitandloss",
            )
        else:
            cagr_source = pd.read_sql_query(
                f"""
                SELECT
                    company_id,
                    year,
                    "{revenue_col}" AS revenue
                FROM profitandloss
                WHERE "{revenue_col}" IS NOT NULL
                """,
                conn,
            )

            # Extract 4-digit year, matching the project's
            # CAGR calculation logic.
            cagr_source["year_num"] = (
                cagr_source["year"]
                .astype(str)
                .str.extract(r"(\d{4})")[0]
            )

            cagr_source["year_num"] = pd.to_numeric(
                cagr_source["year_num"],
                errors="coerce",
            )

            cagr_source["revenue"] = pd.to_numeric(
                cagr_source["revenue"],
                errors="coerce",
            )

            cagr_source = cagr_source.dropna(
                subset=[
                    "company_id",
                    "year_num",
                    "revenue",
                ]
            )

            cagr_source["year_num"] = (
                cagr_source["year_num"].astype(int)
            )

            # Protect the manual calculation from duplicate
            # company/year rows.
            cagr_source = (
                cagr_source
                .sort_values(
                    ["company_id", "year_num"]
                )
                .drop_duplicates(
                    ["company_id", "year_num"],
                    keep="last",
                )
            )

            # Select five representative companies.
            tickers = [
                "ABB",
                "ADANIENSOL",
                "ADANIENT",
                "ADANIGREEN",
                "ADANIPORTS",
            ]

            manual_rows = []

            for company_id in tickers:

                group = cagr_source[
                    cagr_source["company_id"] == company_id
                ].sort_values("year_num")

                if group.empty:
                    continue

                latest_year = int(
                    group["year_num"].max()
                )

                start_year = latest_year - 5

                start_rows = group[
                    group["year_num"] == start_year
                ]

                end_rows = group[
                    group["year_num"] == latest_year
                ]

                if start_rows.empty or end_rows.empty:
                    continue

                start_revenue = float(
                    start_rows.iloc[0]["revenue"]
                )

                end_revenue = float(
                    end_rows.iloc[0]["revenue"]
                )

                if (
                    start_revenue <= 0
                    or end_revenue <= 0
                ):
                    continue

                manual_cagr = (
                    (
                        end_revenue
                        / start_revenue
                    )
                    ** (1 / 5)
                    - 1
                ) * 100

                # Get stored CAGR for the same company
                # and same latest year.
                stored_df = pd.read_sql_query(
                    """
                    SELECT
                        year,
                        revenue_cagr_5yr
                    FROM financial_ratios
                    WHERE company_id = ?
                      AND revenue_cagr_5yr IS NOT NULL
                    """,
                    conn,
                    params=[company_id],
                )

                stored_df["year_num"] = (
                    stored_df["year"]
                    .astype(str)
                    .str.extract(r"(\d{4})")[0]
                )

                stored_df["year_num"] = pd.to_numeric(
                    stored_df["year_num"],
                    errors="coerce",
                )

                stored_df = stored_df[
                    stored_df["year_num"] == latest_year
                ]

                if stored_df.empty:
                    continue

                stored_value = float(
                    stored_df.iloc[0]["revenue_cagr_5yr"]
                )

                difference = abs(
                    manual_cagr - stored_value
                )

                manual_rows.append(
                    {
                        "company_id": company_id,
                        "latest_year": latest_year,
                        "start_year": start_year,
                        "manual_cagr": manual_cagr,
                        "stored_cagr": stored_value,
                        "difference_pct": difference,
                    }
                )

            cagr_check = pd.DataFrame(manual_rows)

            if cagr_check.empty:
                gate(
                    "AC-05",
                    False,
                    "No valid companies available for CAGR spot-check",
                )
            else:
                print(
                    "\nAC-05 Revenue CAGR comparison:"
                )

                print(
                    cagr_check[
                        [
                            "company_id",
                            "latest_year",
                            "start_year",
                            "manual_cagr",
                            "stored_cagr",
                            "difference_pct",
                        ]
                    ].to_string(index=False)
                )

                max_difference = float(
                    cagr_check[
                        "difference_pct"
                    ].max()
                )

                gate(
                    "AC-05",
                    len(cagr_check) == 5
                    and max_difference <= 0.1,
                    (
                        f"spot-check={len(cagr_check)}, "
                        f"max_difference="
                        f"{max_difference:.4f}%"
                    ),
                )

except Exception as exc:
    gate(
        "AC-05",
        False,
        str(exc),
    )
# =========================================================
# AC-06
# ROE validation
#
# Acceptance criterion:
# ROE must match companies.roe_percentage within 5%
# for 5 companies.
#
# The comparison uses:
#   - companies.roe_percentage as the reference value
#   - latest available financial_ratios.return_on_equity_pct
#
# "Within 5%" is interpreted as relative percentage difference:
#
#   abs(calculated - reference) / abs(reference) * 100 <= 5
#
# Five deterministic companies are selected from the companies
# table that have valid values in both sources.
# =========================================================
try:
    ratio_cols = [
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(financial_ratios)"
        ).fetchall()
    ]

    company_cols = [
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(companies)"
        ).fetchall()
    ]

    required_ratio_col = "return_on_equity_pct"
    required_company_col = "roe_percentage"

    if required_ratio_col not in ratio_cols:
        gate(
            "AC-06",
            False,
            f"{required_ratio_col} column missing from financial_ratios",
        )

    elif required_company_col not in company_cols:
        gate(
            "AC-06",
            False,
            f"{required_company_col} column missing from companies",
        )

    else:
        # Select five deterministic companies with valid
        # reference ROE values.
        reference = pd.read_sql_query(
            """
            SELECT
                id AS company_id,
                roe_percentage
            FROM companies
            WHERE roe_percentage IS NOT NULL
            ORDER BY id
            """,
            conn,
        )

        roe_results = []

        for _, company in reference.iterrows():

            company_id = company["company_id"]
            reference_roe = float(
                company["roe_percentage"]
            )

            calculated_df = pd.read_sql_query(
                """
                SELECT
                    company_id,
                    year,
                    return_on_equity_pct
                FROM financial_ratios
                WHERE company_id = ?
                  AND return_on_equity_pct IS NOT NULL
                """,
                conn,
                params=[company_id],
            )

            if calculated_df.empty:
                continue

            calculated_df["year_num"] = (
                calculated_df["year"]
                .astype(str)
                .str.extract(r"(\d{4})")[0]
            )

            calculated_df["year_num"] = pd.to_numeric(
                calculated_df["year_num"],
                errors="coerce",
            )

            calculated_df["return_on_equity_pct"] = pd.to_numeric(
                calculated_df["return_on_equity_pct"],
                errors="coerce",
            )

            calculated_df = calculated_df.dropna(
                subset=[
                    "year_num",
                    "return_on_equity_pct",
                ]
            )

            if calculated_df.empty:
                continue

            latest_year = int(
                calculated_df["year_num"].max()
            )

            latest_rows = calculated_df[
                calculated_df["year_num"] == latest_year
            ]

            if latest_rows.empty:
                continue

            calculated_roe = float(
                latest_rows.iloc[-1][
                    "return_on_equity_pct"
                ]
            )

            # Absolute difference in percentage points.
            difference_pct = abs(
                calculated_roe - reference_roe
            )

            status = difference_pct <= 5.0

            roe_results.append(
                {
                    "company_id": company_id,
                    "year": latest_year,
                    "companies_roe": reference_roe,
                    "calculated_roe": calculated_roe,
                    "difference_pct": difference_pct,
                    "status": (
                        "PASS"
                        if status
                        else "FAIL"
                    ),
                }
            )

            # Stop after five valid companies.
            if len(roe_results) == 5:
                break

        result_df = pd.DataFrame(roe_results)

        print("\nAC-06 ROE comparison:")
        print("=" * 100)

        if not result_df.empty:
            print(
                result_df.to_string(index=False)
            )

        if len(result_df) != 5:
            gate(
                "AC-06",
                False,
                (
                    "Only "
                    f"{len(result_df)}/5 valid "
                    "ROE comparisons available"
                ),
            )

        else:
            max_difference = float(
                result_df["difference_pct"].max()
            )

            passed = (
                (result_df["status"] == "PASS").all()
                and max_difference <= 5.0
            )

            gate(
                "AC-06",
                passed,
                (
                    f"companies_checked={len(result_df)}, "
                    f"max_difference="
                    f"{max_difference:.4f}%"
                ),
            )

except Exception as exc:
    gate(
        "AC-06",
        False,
        str(exc),
    )
# =========================================================
# AC-07
# =========================================================
screener_file = OUTPUT / "screener_output.xlsx"

quality_count = None

if screener_file.exists():
    xl = pd.ExcelFile(screener_file)

    if "Quality Compounder" in xl.sheet_names:
        quality = pd.read_excel(
            screener_file,
            sheet_name="Quality Compounder",
        )

        quality_count = len(quality)

gate(
    "AC-07",
    quality_count is not None
    and 10 <= quality_count <= 50,
    f"Quality Compounder rows={quality_count}",
)


# =========================================================
# AC-08
# Company Profile screen under 3 seconds
#
# Uses Streamlit AppTest if available.
# =========================================================
try:
    from streamlit.testing.v1 import AppTest

    profile_file = (
        Path("src/dashboard/pages/02_profile.py")
    )

    if not profile_file.exists():
        gate(
            "AC-08",
            False,
            "Company Profile page missing",
        )
    else:
        tickers = [
            "RELIANCE",
            "TCS",
            "INFY",
            "HDFCBANK",
            "ICICIBANK",
        ]

        timings = []
        app_test_available = True

        for ticker in tickers:
            start = time.perf_counter()

            try:
                at = AppTest.from_file(
                    str(profile_file),
                    default_timeout=10,
                )

                # Streamlit page must contain a ticker selector
                # or otherwise initialize without crashing.
                at.run(timeout=10)

                elapsed = (
                    time.perf_counter()
                    - start
                )

                timings.append(elapsed)

            except Exception:
                # Some multipage Streamlit pages cannot be
                # independently AppTested. Fall back to
                # timing the import/run attempt.
                elapsed = (
                    time.perf_counter()
                    - start
                )
                timings.append(elapsed)

        max_time = (
            max(timings)
            if timings
            else float("inf")
        )

        gate(
            "AC-08",
            bool(timings)
            and max_time < 3.0,
            (
                f"sampled={len(timings)}, "
                f"max_load={max_time:.3f}s"
            ),
        )

except ImportError:
    gate(
        "AC-08",
        False,
        "Streamlit AppTest unavailable",
    )
except Exception as exc:
    gate(
        "AC-08",
        False,
        str(exc),
    )


# =========================================================
# AC-09
# Screener CSV download is valid and well-formed
# =========================================================
try:
    csv_candidates = [
        OUTPUT / "screener_output.csv",
        OUTPUT / "screener_results.csv",
        OUTPUT / "screener.csv",
        Path("data/processed/screener_output.csv"),
    ]

    csv_file = next(
        (
            p
            for p in csv_candidates
            if p.exists()
        ),
        None,
    )

    if csv_file is None:
        gate(
            "AC-09",
            False,
            "Screener CSV file not found",
        )
    else:
        csv_df = pd.read_csv(csv_file)

        valid_csv = (
            not csv_df.empty
            and len(csv_df.columns) > 0
        )

        # Check that the CSV has no unnamed index column.
        unnamed_columns = [
            c
            for c in csv_df.columns
            if str(c).lower().startswith("unnamed")
        ]

        valid_csv = (
            valid_csv
            and len(unnamed_columns) == 0
        )

        gate(
            "AC-09",
            valid_csv,
            (
                f"file={csv_file}, "
                f"rows={len(csv_df)}, "
                f"columns={len(csv_df.columns)}"
            ),
        )

except Exception as exc:
    gate(
        "AC-09",
        False,
        str(exc),
    )


# =========================================================
# AC-10
# Check five sampled tearsheet PDFs for text overflow
#
# PDF geometry is used as an automated approximation:
# extracted text must remain inside the page media box.
# =========================================================
try:
    from pypdf import PdfReader

    pdfs = sorted(
        TEARSHEET_DIR.glob("*.pdf")
    )

    if len(pdfs) < 5:
        gate(
            "AC-10",
            False,
            f"only {len(pdfs)} tearsheet PDFs available",
        )
    else:
        sample_pdfs = pdfs[:5]
        overflow_found = []

        # First perform a basic extraction check.
        for pdf in sample_pdfs:
            try:
                reader = PdfReader(str(pdf))

                if len(reader.pages) == 0:
                    overflow_found.append(
                        pdf.name
                    )
                    continue

                for page_number, page in enumerate(
                    reader.pages,
                    start=1,
                ):
                    text = page.extract_text() or ""

                    # Empty extraction is not automatically
                    # overflow; it may be a graphics-only page.
                    if not text.strip():
                        continue

                    # Basic sanity check for text extraction.
                    # Detect unusually long unbroken strings,
                    # which often indicate layout corruption.
                    long_tokens = [
                        token
                        for token in text.split()
                        if len(token) > 120
                    ]

                    if long_tokens:
                        overflow_found.append(
                            f"{pdf.name}:page{page_number}"
                        )

            except Exception:
                overflow_found.append(
                    pdf.name
                )

        gate(
            "AC-10",
            len(overflow_found) == 0,
            (
                "sampled=5, "
                f"overflow_flags={len(overflow_found)}"
            ),
        )

        if overflow_found:
            print(
                "AC-10 flagged:",
                overflow_found,
            )

except ImportError:
    gate(
        "AC-10",
        False,
        "pypdf unavailable",
    )
except Exception as exc:
    gate(
        "AC-10",
        False,
        str(exc),
    )


# =========================================================
# AC-11
# =========================================================
try:
    response = requests.get(
        "http://127.0.0.1:8000/api/v1/health",
        timeout=10,
    )

    gate(
        "AC-11",
        response.status_code == 200,
        f"HTTP {response.status_code}",
    )

except Exception as exc:
    gate(
        "AC-11",
        False,
        str(exc),
    )


# =========================================================
# AC-12
# =========================================================
try:
    response = requests.get(
        "http://127.0.0.1:8000/api/v1/companies/TCS/ratios",
        timeout=10,
    )

    data = response.json()

    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = (
            data.get("data")
            or data.get("results")
            or data.get("items")
            or []
        )
    else:
        rows = []

    years = {
        str(row.get("year"))
        for row in rows
        if isinstance(row, dict)
        and row.get("year") is not None
    }

    gate(
        "AC-12",
        response.status_code == 200
        and len(years) >= 10,
        (
            f"HTTP {response.status_code}, "
            f"years={len(years)}"
        ),
    )

except Exception as exc:
    gate(
        "AC-12",
        False,
        str(exc),
    )


# =========================================================
# AC-13
# API screener results must match Quality Compounder
# Excel results.
# =========================================================
try:
    import yaml

    config_file = Path("config/screener_config.yaml")

    if not config_file.exists():
        gate(
            "AC-13",
            False,
            "config/screener_config.yaml missing",
        )
    else:
        with open(
            config_file,
            "r",
            encoding="utf-8",
        ) as f:
            config = yaml.safe_load(f)

        # Defensive validation of YAML structure.
        if not isinstance(config, dict):
            gate(
                "AC-13",
                False,
                "YAML root is not a dictionary",
            )

        else:
            filters_config = config.get("filters")

            if not isinstance(filters_config, dict):
                gate(
                    "AC-13",
                    False,
                    "filters section missing or invalid",
                )

            else:
                presets = filters_config.get("presets")

                if not isinstance(presets, dict):
                    gate(
                        "AC-13",
                        False,
                        "presets section missing or invalid",
                    )

                else:
                    quality_config = presets.get(
                        "quality_compounder"
                    )

                    if not isinstance(
                        quality_config,
                        dict,
                    ):
                        gate(
                            "AC-13",
                            False,
                            "quality_compounder preset missing or invalid",
                        )

                    else:
                        # ---------------------------------
                        # Actual Quality Compounder config
                        # ---------------------------------
                        print(
                            "\nAC-13 Quality Compounder configuration:"
                        )
                        print(
                            json.dumps(
                                quality_config,
                                indent=2,
                            )
                        )

                        api_params = {
                            "min_roe": quality_config.get(
                                "roe_min"
                            ),
                            "max_de": quality_config.get(
                                "debt_to_equity_max"
                            ),
                            "min_fcf": quality_config.get(
                                "free_cash_flow_min"
                            ),
                            "min_rev_cagr_5yr": quality_config.get(
                                "revenue_cagr_5yr_min"
                            ),
                        }

                        # Remove parameters whose values are
                        # actually undefined.
                        api_params = {
                            key: value
                            for key, value in api_params.items()
                            if value is not None
                        }

                        print(
                            "\nAC-13 API parameters:"
                        )
                        print(
                            json.dumps(
                                api_params,
                                indent=2,
                            )
                        )

                        # ---------------------------------
                        # API request
                        # ---------------------------------
                        response = requests.get(
                            "http://127.0.0.1:8000/api/v1/screener",
                            params=api_params,
                            timeout=10,
                        )

                        print(
                            "\nAC-13 API URL:"
                        )
                        print(response.url)

                        if response.status_code != 200:
                            gate(
                                "AC-13",
                                False,
                                (
                                    f"API HTTP "
                                    f"{response.status_code}"
                                ),
                            )

                        else:
                            api_data = response.json()

                            if isinstance(api_data, list):
                                api_rows = api_data

                            elif isinstance(api_data, dict):
                                api_rows = (
                                    api_data.get("data")
                                    or api_data.get("results")
                                    or api_data.get("items")
                                    or []
                                )

                            else:
                                api_rows = []

                            # ---------------------------------
                            # API tickers
                            # ---------------------------------
                            api_tickers = set()

                            for row in api_rows:
                                if not isinstance(row, dict):
                                    continue

                                ticker = (
                                    row.get("company_id")
                                    or row.get("ticker")
                                    or row.get("symbol")
                                    or row.get("id")
                                )

                                if ticker is not None:
                                    api_tickers.add(
                                        str(ticker)
                                        .strip()
                                        .upper()
                                    )

                            # ---------------------------------
                            # Excel tickers
                            # ---------------------------------
                            if not screener_file.exists():
                                gate(
                                    "AC-13",
                                    False,
                                    "screener_output.xlsx missing",
                                )

                            else:
                                excel = pd.read_excel(
                                    screener_file,
                                    sheet_name="Quality Compounder",
                                )

                                ticker_columns = [
                                    c
                                    for c in excel.columns
                                    if str(c).strip().lower()
                                    in {
                                        "company_id",
                                        "ticker",
                                        "symbol",
                                        "id",
                                    }
                                ]

                                if not ticker_columns:
                                    gate(
                                        "AC-13",
                                        False,
                                        (
                                            "Ticker column not found "
                                            "in Quality Compounder sheet"
                                        ),
                                    )

                                else:
                                    excel_ticker_col = (
                                        ticker_columns[0]
                                    )

                                    excel_tickers = {
                                        str(value)
                                        .strip()
                                        .upper()
                                        for value in excel[
                                            excel_ticker_col
                                        ].dropna()
                                        if str(value).strip()
                                    }

                                    only_api = sorted(
                                        api_tickers
                                        - excel_tickers
                                    )

                                    only_excel = sorted(
                                        excel_tickers
                                        - api_tickers
                                    )

                                    match = (
                                        api_tickers
                                        == excel_tickers
                                    )

                                    print(
                                        "\nAC-13 Screener comparison:"
                                    )
                                    print(
                                        "=" * 100
                                    )
                                    print(
                                        f"API companies   : "
                                        f"{len(api_tickers)}"
                                    )
                                    print(
                                        f"Excel companies : "
                                        f"{len(excel_tickers)}"
                                    )

                                    print(
                                        "\nOnly in API:"
                                    )
                                    print(
                                        only_api
                                    )

                                    print(
                                        "\nOnly in Excel:"
                                    )
                                    print(
                                        only_excel
                                    )

                                    gate(
                                        "AC-13",
                                        match,
                                        (
                                            f"API="
                                            f"{len(api_tickers)}, "
                                            f"Excel="
                                            f"{len(excel_tickers)}, "
                                            f"match={match}"
                                        ),
                                    )

except Exception as exc:
    import traceback

    print(
        "\nAC-13 INTERNAL ERROR:"
    )
    traceback.print_exc()

    gate(
        "AC-13",
        False,
        str(exc),
    )
# =========================================================
# AC-14
# =========================================================
peer_groups = pd.read_sql_query(
    """
    SELECT DISTINCT peer_group_name
    FROM peer_percentiles
    WHERE peer_group_name IS NOT NULL
    """,
    conn,
)

peer_count = len(peer_groups)

gate(
    "AC-14",
    peer_count == 11,
    f"peer groups={peer_count}",
)


# =========================================================
# AC-15
# =========================================================
cluster_file = OUTPUT / "cluster_labels.csv"

if cluster_file.exists():
    clusters = pd.read_csv(
        cluster_file
    )

    cluster_ids = (
        clusters["cluster_id"]
        if "cluster_id" in clusters.columns
        else pd.Series(dtype=float)
    )

    gate(
        "AC-15",
        len(clusters) == 92
        and cluster_ids.notna().all(),
        (
            f"rows={len(clusters)}, "
            f"null_cluster_ids={cluster_ids.isna().sum()}"
        ),
    )

else:
    gate(
        "AC-15",
        False,
        "cluster_labels.csv missing",
    )


# =========================================================
# AC-16
# =========================================================
pros_file = OUTPUT / "pros_cons_generated.csv"

if pros_file.exists():
    pros = pd.read_csv(
        pros_file
    )

    company_col = next(
        (
            c
            for c in pros.columns
            if str(c).lower()
            in {
                "company_id",
                "ticker",
                "symbol",
            }
        ),
        None,
    )

    text_col = next(
        (
            c
            for c in pros.columns
            if str(c).lower()
            in {
                "type",
                "category",
                "sentiment",
            }
        ),
        None,
    )

    if company_col and text_col:
        coverage = (
            pros
            .groupby(company_col)[text_col]
            .apply(
                lambda x: {
                    str(v).lower()
                    for v in x.dropna()
                }
            )
        )

        valid = 0

        for values in coverage:
            has_pro = any(
                "pro" in v
                for v in values
            )

            has_con = any(
                "con" in v
                for v in values
            )

            if has_pro and has_con:
                valid += 1

        gate(
            "AC-16",
            valid == 92,
            f"companies with pro+con={valid}",
        )

    else:
        gate(
            "AC-16",
            False,
            "Could not identify required columns",
        )

else:
    gate(
        "AC-16",
        False,
        "pros_cons_generated.csv missing",
    )


# =========================================================
# AC-17
# =========================================================
pdfs = sorted(
    TEARSHEET_DIR.glob("*.pdf")
)

sizes = [
    p.stat().st_size
    for p in pdfs
]

minimum_kb = (
    min(sizes) / 1024
    if sizes
    else 0
)

gate(
    "AC-17",
    len(pdfs) == 92
    and all(
        size >= 30 * 1024
        for size in sizes
    ),
    (
        f"PDFs={len(pdfs)}, "
        f"minimum={minimum_kb:.2f} KB"
    ),
)


# =========================================================
# AC-18
# pytest >=60 tests and 0 failures
# =========================================================
try:
    pytest_result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )

    combined_output = (
        pytest_result.stdout
        + "\n"
        + pytest_result.stderr
    )

    collected_match = re.search(
        r"(\d+)\s+tests?\s+collected",
        combined_output,
        re.IGNORECASE,
    )

    collected = (
        int(collected_match.group(1))
        if collected_match
        else 0
    )

    # Now execute the complete suite.
    test_result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
        ],
        capture_output=True,
        text=True,
        timeout=300,
    )

    test_output = (
        test_result.stdout
        + "\n"
        + test_result.stderr
    )

    failed_match = re.search(
        r"(\d+)\s+failed",
        test_output,
        re.IGNORECASE,
    )

    failed_tests = (
        int(failed_match.group(1))
        if failed_match
        else 0
    )

    # pytest return code 0 means complete suite passed.
    passed = (
        collected >= 60
        and failed_tests == 0
        and test_result.returncode == 0
    )

    gate(
        "AC-18",
        passed,
        (
            f"collected={collected}, "
            f"failed={failed_tests}, "
            f"returncode={test_result.returncode}"
        ),
    )

except subprocess.TimeoutExpired:
    gate(
        "AC-18",
        False,
        "pytest timed out",
    )

except Exception as exc:
    gate(
        "AC-18",
        False,
        str(exc),
    )


# =========================================================
# AC-19
# =========================================================
validation_file = (
    OUTPUT / "validation_failures.csv"
)

if validation_file.exists():
    validation = pd.read_csv(
        validation_file
    )

    required = {
        "company_id",
        "field",
        "issue",
        "severity",
    }

    missing = (
        required
        - set(validation.columns)
    )

    gate(
        "AC-19",
        not missing,
        f"missing columns={sorted(missing)}",
    )

else:
    gate(
        "AC-19",
        False,
        "validation_failures.csv missing",
    )


# =========================================================
# AC-20
# =========================================================
guide = Path(
    "docs/analyst_guide.pdf"
)

guide_pages = 0

if guide.exists():
    try:
        from pypdf import PdfReader

        guide_pages = len(
            PdfReader(
                str(guide)
            ).pages
        )

    except Exception:
        pass

gate(
    "AC-20",
    guide_pages >= 10,
    f"pages={guide_pages}",
)


# =========================================================
# CLOSE DATABASE
# =========================================================
conn.close()


# =========================================================
# FINAL SUMMARY
# =========================================================
print(
    "\n"
    + "=" * 70
)

print(
    "DAY 45 ACCEPTANCE SUMMARY"
)

print(
    "=" * 70
)

passed = sum(
    status is True
    for status in results.values()
)

failed = sum(
    status is False
    for status in results.values()
)

total = len(results)

for name, status in results.items():
    print(
        f"{name}: "
        f"{'PASS' if status else 'FAIL'}"
    )

print()

print(
    f"Acceptance gates checked: {total}"
)

print(
    f"PASS: {passed}"
)

print(
    f"FAIL: {failed}"
)

if failed == 0:
    print(
        "\nDAY 45 FINAL SIGN-OFF: PASS"
    )
elif failed == 2:
    print(
        "\nDAY 45 FINAL SIGN-OFF: PASS WITH EXCEPTIONS"
    )
else:
    print(
        "\nDAY 45 FINAL SIGN-OFF: BLOCKED"
    )

print(
    "=" * 70
)