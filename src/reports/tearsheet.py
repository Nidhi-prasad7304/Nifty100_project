"""
Day 34 — Company & Sector PDF Report Generator

Company tearsheet
-----------------
Generates a 2-page financial tearsheet.

Page 1
- Navy header with company name and ticker
- 6 KPI tiles in 2 rows x 3 columns
- 10-year Revenue and Net Profit bar charts
- ROE / ROCE dual-axis line chart

Page 2
- Balance Sheet composition stacked bar chart
- Latest-year Cash Flow waterfall
- Pros section
- Cons section
- Capital Allocation badge

Day 34 batch
------------
- Generate tearsheets for all companies in `companies`
- Skip companies with fewer than 3 years of usable P&L data
- Save skipped tickers to output/skipped_tearsheets.csv
- Generate one sector PDF per sector
- Sector PDF contains:
    * sector summary with median KPIs
    * all companies in the sector
    * 8 metrics per company
- All report tables use Paragraph cells for WORDWRAP.
- Prints batch count and sector count for verification.

The script reads existing project data and does not modify source tables.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

# =====================================================================
# PROJECT PATHS
# =====================================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DB_PATH = PROJECT_ROOT / "data" / "db" / "nifty100.db"

TEARSHEET_DIR = PROJECT_ROOT / "output" / "reports" / "tearsheets"
SECTOR_DIR = PROJECT_ROOT / "output" / "reports" / "sector"

PROS_CONS_FILE = PROJECT_ROOT / "output" / "pros_cons_generated.csv"
CAPITAL_ALLOCATION_FILE = PROJECT_ROOT / "output" / "capital_allocation.csv"

SKIPPED_FILE = PROJECT_ROOT / "output" / "skipped_tearsheets.csv"
BATCH_RESULTS_FILE = PROJECT_ROOT / "output" / "tearsheet_batch_results.csv"
SECTOR_RESULTS_FILE = PROJECT_ROOT / "output" / "sector_report_results.csv"
TEST_RESULTS_FILE = PROJECT_ROOT / "output" / "tearsheet_test_results.csv"


# =====================================================================
# PAGE SETTINGS
# =====================================================================

PAGE_WIDTH, PAGE_HEIGHT = A4

LEFT_MARGIN = 14 * mm
RIGHT_MARGIN = 14 * mm
TOP_MARGIN = 14 * mm
BOTTOM_MARGIN = 14 * mm

CONTENT_WIDTH = PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN
CONTENT_HEIGHT = PAGE_HEIGHT - TOP_MARGIN - BOTTOM_MARGIN


# =====================================================================
# COLORS
# =====================================================================

NAVY = colors.HexColor("#0B1F3A")
LIGHT_NAVY = colors.HexColor("#17365D")
GREEN = colors.HexColor("#16803C")
LIGHT_GREEN = colors.HexColor("#E8F5E9")
RED = colors.HexColor("#C62828")
LIGHT_RED = colors.HexColor("#FFEBEE")
GREY = colors.HexColor("#6B7280")
LIGHT_GREY = colors.HexColor("#F3F4F6")
MID_GREY = colors.HexColor("#D1D5DB")
WHITE = colors.white
BLACK = colors.HexColor("#111827")
BLUE = colors.HexColor("#2563EB")
ORANGE = colors.HexColor("#F59E0B")


# =====================================================================
# PDF STYLES
# =====================================================================

styles = getSampleStyleSheet()

BODY_STYLE = ParagraphStyle(
    "Body",
    parent=styles["BodyText"],
    fontName="Helvetica",
    fontSize=7.5,
    leading=9.5,
    textColor=BLACK,
)

SMALL_STYLE = ParagraphStyle(
    "Small",
    parent=BODY_STYLE,
    fontSize=6.5,
    leading=8,
)

TABLE_STYLE = ParagraphStyle(
    "Table",
    parent=BODY_STYLE,
    fontSize=6.7,
    leading=8.2,
)

TABLE_HEADER_STYLE = ParagraphStyle(
    "TableHeader",
    parent=TABLE_STYLE,
    fontName="Helvetica-Bold",
    textColor=WHITE,
    alignment=TA_CENTER,
    fontSize=6.6,
    leading=8,
)

KPI_VALUE_STYLE = ParagraphStyle(
    "KPIValue",
    parent=BODY_STYLE,
    fontName="Helvetica-Bold",
    fontSize=14,
    leading=16,
    alignment=TA_CENTER,
    textColor=NAVY,
)

KPI_LABEL_STYLE = ParagraphStyle(
    "KPILabel",
    parent=BODY_STYLE,
    fontSize=6.5,
    leading=8,
    alignment=TA_CENTER,
    textColor=GREY,
)

SECTION_STYLE = ParagraphStyle(
    "Section",
    parent=BODY_STYLE,
    fontName="Helvetica-Bold",
    fontSize=10,
    leading=12,
    textColor=NAVY,
    spaceAfter=4,
)

PRO_STYLE = ParagraphStyle(
    "Pro",
    parent=BODY_STYLE,
    fontSize=7.2,
    leading=9,
    leftIndent=8,
    firstLineIndent=-6,
    textColor=GREEN,
)

CON_STYLE = ParagraphStyle(
    "Con",
    parent=BODY_STYLE,
    fontSize=7.2,
    leading=9,
    leftIndent=8,
    firstLineIndent=-6,
    textColor=RED,
)

BADGE_STYLE = ParagraphStyle(
    "Badge",
    parent=BODY_STYLE,
    fontName="Helvetica-Bold",
    fontSize=9,
    leading=11,
    alignment=TA_CENTER,
    textColor=WHITE,
)


# =====================================================================
# DATABASE
# =====================================================================


def get_connection() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")
    return sqlite3.connect(DB_PATH)


def table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    result = pd.read_sql_query(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table' AND name = ?
        """,
        conn,
        params=[table_name],
    )
    return not result.empty


# =====================================================================
# GENERAL HELPERS
# =====================================================================


def safe_float(value) -> float | None:
    try:
        if pd.isna(value):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def normalize_year(df: pd.DataFrame) -> pd.DataFrame:
    """
    Return a copy with a normalized integer `year_num` column.

    Supports year values such as:
        2024
        "2024"
        "FY2024"
        "Mar 2024"
        "2024-03-31"
    """

    if df is None:
        return pd.DataFrame()

    if df.empty:
        return df.copy()

    result = df.copy()

    if "year" in result.columns:
        source = result["year"].astype(str)
    elif "year_num" in result.columns:
        source = result["year_num"].astype(str)
    else:
        return pd.DataFrame()

    result["year_num"] = source.str.extract(r"((?:19|20)\d{2})", expand=False)

    result["year_num"] = pd.to_numeric(
        result["year_num"],
        errors="coerce",
    )

    result = result.dropna(subset=["year_num"]).copy()

    if result.empty:
        return result

    result["year_num"] = result["year_num"].astype(int)

    return result


def find_column(
    df: pd.DataFrame,
    candidates: list[str],
) -> str | None:
    if df.empty:
        return None

    normalized = {str(c).strip().lower(): c for c in df.columns}

    for candidate in candidates:
        if candidate.lower() in normalized:
            return normalized[candidate.lower()]

    for column in df.columns:
        col_lower = str(column).strip().lower()
        for candidate in candidates:
            if candidate.lower() in col_lower:
                return column

    return None


def format_number(value) -> str:
    value = safe_float(value)
    if value is None:
        return "N/A"

    abs_value = abs(value)

    if abs_value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if abs_value >= 1_000:
        return f"{value / 1_000:.1f}K"

    return f"{value:,.1f}"


def format_percent(value) -> str:
    value = safe_float(value)
    if value is None:
        return "N/A"
    return f"{value:.1f}%"


def safe_filename(value: str) -> str:
    value = str(value).strip()
    value = re.sub(r"[^\w\s.-]", "_", value)
    value = re.sub(r"\s+", "_", value)
    return value.strip("._") or "UNKNOWN"


def escape_paragraph_text(value) -> str:
    if value is None:
        return ""
    text = str(value)
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# =====================================================================
# COMPANY DATA
# =====================================================================


def load_company_data(ticker: str) -> dict:
    ticker = ticker.strip().upper()
    conn = get_connection()

    try:
        if not table_exists(conn, "companies"):
            raise ValueError("companies table not found.")

        company_df = pd.read_sql_query(
            """
            SELECT *
            FROM companies
            WHERE UPPER(TRIM(id)) = ?
            """,
            conn,
            params=[ticker],
        )

        if company_df.empty:
            raise ValueError(f"Company '{ticker}' not found.")

        company_id = company_df.iloc[0]["id"]

        pnl = pd.DataFrame()
        if table_exists(conn, "profitandloss"):
            pnl = pd.read_sql_query(
                """
                SELECT company_id, year, sales,
                       operating_profit, net_profit
                FROM profitandloss
                WHERE company_id = ?
                """,
                conn,
                params=[company_id],
            )

        balance = pd.DataFrame()
        if table_exists(conn, "balancesheet"):
            balance = pd.read_sql_query(
                """
                SELECT *
                FROM balancesheet
                WHERE company_id = ?
                """,
                conn,
                params=[company_id],
            )

        cashflow = pd.DataFrame()
        if table_exists(conn, "cashflow"):
            cashflow = pd.read_sql_query(
                """
                SELECT company_id, year,
                       operating_activity,
                       investing_activity,
                       financing_activity
                FROM cashflow
                WHERE company_id = ?
                """,
                conn,
                params=[company_id],
            )

        ratios = pd.DataFrame()
        if table_exists(conn, "financial_ratios"):
            ratios = pd.read_sql_query(
                """
                SELECT *
                FROM financial_ratios
                WHERE company_id = ?
                """,
                conn,
                params=[company_id],
            )

        return {
            "company": company_df.iloc[0].to_dict(),
            "pnl": pnl,
            "balance": balance,
            "cashflow": cashflow,
            "ratios": ratios,
        }

    finally:
        conn.close()


def get_company_universe() -> pd.DataFrame:
    conn = get_connection()
    try:
        if not table_exists(conn, "companies"):
            raise ValueError("companies table not found.")

        return pd.read_sql_query(
            "SELECT * FROM companies ORDER BY id",
            conn,
        )
    finally:
        conn.close()


def get_company_name(company: dict, ticker: str) -> str:
    return str(
        company.get("name")
        or company.get("company_name")
        or company.get("company")
        or ticker
    ).strip()


def get_sector(company: dict) -> str:
    value = (
        company.get("broad_sector")
        or company.get("sector")
        or company.get("industry")
        or "Unknown"
    )
    return str(value).strip() or "Unknown"


# =====================================================================
# KPI EXTRACTION
# =====================================================================


def latest_ratio(
    ratios: pd.DataFrame,
    candidates: list[str],
):
    if ratios.empty:
        return None

    df = normalize_year(ratios)

    if df.empty or "year_num" not in df.columns:
        return None

    column = find_column(df, candidates)

    if column is None:
        return None

    df = df.sort_values("year_num")

    return safe_float(df.iloc[-1][column])


def latest_numeric_from_pnl(
    pnl: pd.DataFrame,
    column: str,
):
    pnl = normalize_year(pnl)
    if pnl.empty or column not in pnl.columns:
        return None

    pnl = pnl.sort_values("year_num")
    return safe_float(pnl.iloc[-1][column])


def latest_fcf(data: dict):
    cashflow = normalize_year(data["cashflow"])
    if cashflow.empty:
        return None

    cashflow = cashflow.sort_values("year_num")
    row = cashflow.iloc[-1]

    cfo = safe_float(row.get("operating_activity"))
    cfi = safe_float(row.get("investing_activity"))

    if cfo is None or cfi is None:
        return None

    return cfo + cfi


def calculate_kpis(data: dict) -> list[tuple[str, str]]:
    pnl = normalize_year(data["pnl"])

    revenue = latest_numeric_from_pnl(pnl, "sales")
    net_profit = latest_numeric_from_pnl(pnl, "net_profit")

    roe = latest_ratio(
        data["ratios"],
        [
            "return_on_equity_pct",
            "roe",
            "roe_pct",
            "return_on_equity",
        ],
    )

    roce = latest_ratio(
        data["ratios"],
        [
            "return_on_capital_employed_pct",
            "return_on_capital_employed",
            "roce",
            "roce_pct",
        ],
    )

    debt_equity = latest_ratio(
        data["ratios"],
        [
            "debt_to_equity",
            "debt_equity",
            "debt_to_equity_ratio",
        ],
    )

    return [
        ("Revenue", format_number(revenue)),
        ("Net Profit", format_number(net_profit)),
        ("ROE", format_percent(roe)),
        ("ROCE", format_percent(roce)),
        ("Debt / Equity", format_number(debt_equity)),
        ("Free Cash Flow", format_number(latest_fcf(data))),
    ]


def get_tearsheet_year_count(data: dict) -> int:
    """
    Day 34 skip rule:
    skip only when the company has fewer than 3 usable P&L years.
    """

    pnl = normalize_year(data["pnl"])

    if pnl.empty or "year_num" not in pnl.columns:
        return 0

    required = ["sales", "net_profit"]
    existing = [c for c in required if c in pnl.columns]

    if not existing:
        return 0

    usable = pnl[["year_num"] + existing].copy()

    for col in existing:
        usable[col] = pd.to_numeric(
            usable[col],
            errors="coerce",
        )

    usable = usable.dropna(
        subset=existing,
        how="all",
    )

    if usable.empty:
        return 0

    return int(usable["year_num"].nunique())


# =====================================================================
# CHARTS
# =====================================================================


def get_pnl_chart_data(pnl: pd.DataFrame) -> pd.DataFrame:
    pnl = normalize_year(pnl)
    if pnl.empty:
        return pd.DataFrame()

    required = {"sales", "net_profit"}
    if not required.issubset(pnl.columns):
        return pd.DataFrame()

    data = pnl[["year_num", "sales", "net_profit"]].copy()

    data["sales"] = pd.to_numeric(data["sales"], errors="coerce")
    data["net_profit"] = pd.to_numeric(data["net_profit"], errors="coerce")

    data = data.dropna(
        subset=["sales", "net_profit"],
        how="all",
    )

    return data.sort_values("year_num").tail(10)


def create_revenue_profit_chart(
    pnl: pd.DataFrame,
    output_path: Path,
) -> Path | None:

    data = get_pnl_chart_data(pnl)
    if data.empty:
        return None

    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.0))
    x = list(range(len(data)))

    axes[0].bar(x, data["sales"].fillna(0))
    axes[0].set_title(
        "Revenue — 10 Years",
        fontsize=9,
        fontweight="bold",
    )
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(
        data["year_num"].astype(str),
        rotation=45,
        fontsize=6,
    )
    axes[0].tick_params(axis="y", labelsize=6)
    axes[0].grid(axis="y", alpha=0.2)

    axes[1].bar(x, data["net_profit"].fillna(0))
    axes[1].set_title(
        "Net Profit — 10 Years",
        fontsize=9,
        fontweight="bold",
    )
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(
        data["year_num"].astype(str),
        rotation=45,
        fontsize=6,
    )
    axes[1].tick_params(axis="y", labelsize=6)
    axes[1].grid(axis="y", alpha=0.2)

    fig.tight_layout()
    fig.savefig(
        output_path,
        dpi=150,
        bbox_inches="tight",
    )
    plt.close(fig)
    return output_path


def get_return_data(ratios: pd.DataFrame) -> pd.DataFrame:
    ratios = normalize_year(ratios)
    if ratios.empty or "year_num" not in ratios.columns:
        return pd.DataFrame()

    roe_column = find_column(
        ratios,
        [
            "return_on_equity_pct",
            "roe",
            "roe_pct",
            "return_on_equity",
        ],
    )

    roce_column = find_column(
        ratios,
        [
            "return_on_capital_employed_pct",
            "return_on_capital_employed",
            "roce",
            "roce_pct",
        ],
    )

    if roe_column is None or roce_column is None:
        return pd.DataFrame()

    result = ratios[["year_num", roe_column, roce_column]].copy()

    result["roe"] = pd.to_numeric(result[roe_column], errors="coerce")
    result["roce"] = pd.to_numeric(result[roce_column], errors="coerce")

    result = result.dropna(
        subset=["roe", "roce"],
        how="all",
    )

    return result.sort_values("year_num").tail(10)[["year_num", "roe", "roce"]]


def create_roe_roce_chart(
    ratios: pd.DataFrame,
    output_path: Path,
) -> Path | None:

    data = get_return_data(ratios)
    if data.empty:
        return None

    fig, ax1 = plt.subplots(figsize=(9.0, 2.7))

    ax1.plot(
        data["year_num"],
        data["roe"],
        marker="o",
        linewidth=1.5,
        label="ROE",
    )
    ax1.set_ylabel("ROE (%)", fontsize=7)
    ax1.tick_params(axis="both", labelsize=6)
    ax1.grid(axis="y", alpha=0.2)

    ax2 = ax1.twinx()
    ax2.plot(
        data["year_num"],
        data["roce"],
        marker="s",
        linewidth=1.5,
        label="ROCE",
    )
    ax2.set_ylabel("ROCE (%)", fontsize=7)
    ax2.tick_params(axis="y", labelsize=6)

    ax1.set_title(
        "ROE vs ROCE — 10 Years",
        fontsize=9,
        fontweight="bold",
    )

    fig.tight_layout()
    fig.savefig(
        output_path,
        dpi=150,
        bbox_inches="tight",
    )
    plt.close(fig)
    return output_path


def find_balance_columns(balance: pd.DataFrame) -> dict[str, str | None]:
    return {
        "equity": find_column(
            balance,
            [
                "shareholders_funds",
                "shareholder_funds",
                "shareholders_equity",
                "equity",
                "net_worth",
            ],
        ),
        "borrowings": find_column(
            balance,
            [
                "borrowings",
                "total_borrowings",
                "debt",
                "total_debt",
            ],
        ),
    }


def create_balance_sheet_chart(
    balance: pd.DataFrame,
    output_path: Path,
) -> Path | None:

    balance = normalize_year(balance)
    if balance.empty:
        return None

    columns = find_balance_columns(balance)
    equity_column = columns["equity"]
    borrowing_column = columns["borrowings"]

    if equity_column is None or borrowing_column is None:
        return None

    data = balance[["year_num", equity_column, borrowing_column]].copy()

    data["equity"] = pd.to_numeric(data[equity_column], errors="coerce")
    data["borrowings"] = pd.to_numeric(data[borrowing_column], errors="coerce")

    data = data.dropna(
        subset=["equity", "borrowings"],
        how="all",
    )

    if data.empty:
        return None

    # Existing balance-sheet schema may not expose total liabilities.
    # Keep "other liabilities" as zero rather than inventing a value.
    data["other_liabilities"] = 0.0
    data = data.sort_values("year_num").tail(10)

    fig, ax = plt.subplots(figsize=(9.0, 3.0))
    years = data["year_num"].astype(str)

    equity = data["equity"].fillna(0)
    borrowings = data["borrowings"].fillna(0)
    other = data["other_liabilities"]

    ax.bar(years, equity, label="Equity")
    ax.bar(
        years,
        borrowings,
        bottom=equity,
        label="Borrowings",
    )
    ax.bar(
        years,
        other,
        bottom=equity + borrowings,
        label="Other Liabilities",
    )

    ax.set_title(
        "Balance Sheet Composition",
        fontsize=9,
        fontweight="bold",
    )
    ax.tick_params(axis="both", labelsize=6)
    ax.legend(fontsize=6, loc="upper left")
    ax.grid(axis="y", alpha=0.2)

    fig.tight_layout()
    fig.savefig(
        output_path,
        dpi=150,
        bbox_inches="tight",
    )
    plt.close(fig)
    return output_path


def create_cashflow_waterfall(
    cashflow: pd.DataFrame,
    output_path: Path,
) -> Path | None:

    cashflow = normalize_year(cashflow)
    if cashflow.empty:
        return None

    cashflow = cashflow.sort_values("year_num")
    latest = cashflow.iloc[-1]

    cfo = safe_float(latest.get("operating_activity"))
    cfi = safe_float(latest.get("investing_activity"))
    cff = safe_float(latest.get("financing_activity"))

    if cfo is None or cfi is None or cff is None:
        return None

    net_cash_flow = cfo + cfi + cff

    labels = ["CFO", "CFI", "CFF", "Net Cash Flow"]
    values = [cfo, cfi, cff, net_cash_flow]

    fig, ax = plt.subplots(figsize=(9.0, 2.8))

    cumulative = 0
    bottoms = []

    for value in values[:3]:
        if value >= 0:
            bottoms.append(cumulative)
            cumulative += value
        else:
            cumulative += value
            bottoms.append(cumulative)

    ax.bar(labels[:3], values[:3], bottom=bottoms)
    ax.bar(labels[3], net_cash_flow)
    ax.axhline(0, linewidth=0.8)

    ax.set_title(
        f"Cash Flow Waterfall — {int(latest['year_num'])}",
        fontsize=9,
        fontweight="bold",
    )
    ax.tick_params(axis="both", labelsize=7)
    ax.grid(axis="y", alpha=0.2)

    fig.tight_layout()
    fig.savefig(
        output_path,
        dpi=150,
        bbox_inches="tight",
    )
    plt.close(fig)
    return output_path


# =====================================================================
# PROS / CONS / CAPITAL ALLOCATION
# =====================================================================


def load_pros_cons(ticker: str) -> tuple[list[str], list[str]]:
    if not PROS_CONS_FILE.exists():
        return [], []

    df = pd.read_csv(PROS_CONS_FILE)
    if df.empty:
        return [], []

    company_column = find_column(
        df,
        ["company_id", "ticker", "symbol"],
    )

    if company_column is None:
        return [], []

    df = df[df[company_column].astype(str).str.strip().str.upper() == ticker.upper()]

    if df.empty:
        return [], []

    pros = []
    cons = []

    pro_columns = [c for c in df.columns if "pro" in str(c).lower()]
    con_columns = [c for c in df.columns if "con" in str(c).lower()]

    for column in pro_columns:
        for value in df[column].tolist():
            if pd.notna(value) and str(value).strip():
                pros.append(str(value).strip())

    for column in con_columns:
        for value in df[column].tolist():
            if pd.notna(value) and str(value).strip():
                cons.append(str(value).strip())

    return pros[:6], cons[:6]


def load_latest_capital_allocation(ticker: str) -> str:
    if not CAPITAL_ALLOCATION_FILE.exists():
        return "N/A"

    df = pd.read_csv(CAPITAL_ALLOCATION_FILE)
    if df.empty:
        return "N/A"

    company_column = find_column(df, ["company_id", "ticker"])
    year_column = find_column(df, ["year"])
    pattern_column = find_column(df, ["pattern_label", "capital_allocation"])

    if company_column is None or year_column is None or pattern_column is None:
        return "N/A"

    df = df[
        df[company_column].astype(str).str.strip().str.upper() == ticker.upper()
    ].copy()

    if df.empty:
        return "N/A"

    df["year_num"] = pd.to_numeric(df[year_column], errors="coerce")
    df = df.dropna(subset=["year_num"])

    if df.empty:
        return "N/A"

    latest = df.sort_values("year_num").iloc[-1]
    return str(latest[pattern_column]).strip()


# =====================================================================
# REPORT HEADER / FOOTER
# =====================================================================


def draw_header(canvas, doc, company_name: str, ticker: str):
    canvas.saveState()

    canvas.setFillColor(NAVY)
    canvas.rect(
        0,
        PAGE_HEIGHT - 25 * mm,
        PAGE_WIDTH,
        25 * mm,
        fill=1,
        stroke=0,
    )

    canvas.setFillColor(WHITE)
    canvas.setFont("Helvetica-Bold", 17)
    canvas.drawString(
        LEFT_MARGIN,
        PAGE_HEIGHT - 14 * mm,
        company_name[:65],
    )

    canvas.setFont("Helvetica", 9)
    canvas.drawString(
        LEFT_MARGIN,
        PAGE_HEIGHT - 20 * mm,
        ticker,
    )

    canvas.restoreState()


def draw_sector_header(canvas, doc, sector_name: str):
    canvas.saveState()

    canvas.setFillColor(NAVY)
    canvas.rect(
        0,
        PAGE_HEIGHT - 25 * mm,
        PAGE_WIDTH,
        25 * mm,
        fill=1,
        stroke=0,
    )

    canvas.setFillColor(WHITE)
    canvas.setFont("Helvetica-Bold", 16)
    canvas.drawString(
        LEFT_MARGIN,
        PAGE_HEIGHT - 14 * mm,
        "Sector Report",
    )

    canvas.setFont("Helvetica", 9)
    canvas.drawString(
        LEFT_MARGIN,
        PAGE_HEIGHT - 20 * mm,
        sector_name[:90],
    )

    canvas.restoreState()


def draw_footer(canvas, doc):
    canvas.saveState()

    canvas.setStrokeColor(MID_GREY)
    canvas.line(
        LEFT_MARGIN,
        9 * mm,
        PAGE_WIDTH - RIGHT_MARGIN,
        9 * mm,
    )

    canvas.setFillColor(GREY)
    canvas.setFont("Helvetica", 6.5)

    canvas.drawString(
        LEFT_MARGIN,
        5 * mm,
        "Nifty100 Financial Analytics",
    )

    canvas.drawRightString(
        PAGE_WIDTH - RIGHT_MARGIN,
        5 * mm,
        f"Page {doc.page}",
    )

    canvas.restoreState()


# =====================================================================
# TABLES
# =====================================================================


def wrapped_table(
    data: list[list],
    col_widths: list[float],
    header: bool = True,
) -> Table:
    """
    Every cell is a Paragraph.

    This is intentional: ReportLab Paragraph cells provide WORDWRAP
    and prevent long company names / sector labels / metric text
    from overflowing the table boundary.
    """

    wrapped = []

    for row_index, row in enumerate(data):
        wrapped_row = []

        for value in row:
            style = TABLE_HEADER_STYLE if row_index == 0 and header else TABLE_STYLE

            wrapped_row.append(
                Paragraph(
                    escape_paragraph_text(value),
                    style,
                )
            )

        wrapped.append(wrapped_row)

    table = Table(
        wrapped,
        colWidths=col_widths,
        repeatRows=1 if header else 0,
        hAlign="CENTER",
    )

    commands = [
        ("GRID", (0, 0), (-1, -1), 0.4, MID_GREY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]

    if header:
        commands.append(("BACKGROUND", (0, 0), (-1, 0), NAVY))

    table.setStyle(TableStyle(commands))
    return table


def create_kpi_tiles(kpis: list[tuple[str, str]]) -> Table:
    rows = []

    for row_start in range(0, len(kpis), 3):
        row = []

        for label, value in kpis[row_start : row_start + 3]:
            tile = Table(
                [
                    [Paragraph(value, KPI_VALUE_STYLE)],
                    [Paragraph(label, KPI_LABEL_STYLE)],
                ],
                colWidths=[CONTENT_WIDTH / 3 - 5 * mm],
                rowHeights=[10 * mm, 7 * mm],
            )

            tile.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GREY),
                        ("BOX", (0, 0), (-1, -1), 0.5, MID_GREY),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ]
                )
            )
            row.append(tile)

        while len(row) < 3:
            row.append("")

        rows.append(row)

    table = Table(
        rows,
        colWidths=[CONTENT_WIDTH / 3] * 3,
        hAlign="CENTER",
    )

    table.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )

    return table


def create_bullet_section(
    title: str,
    items: list[str],
    style: ParagraphStyle,
) -> list:
    elements = [Paragraph(title, SECTION_STYLE)]

    if not items:
        items = ["No generated items available."]

    for item in items:
        elements.append(
            Paragraph(
                f"• {escape_paragraph_text(item)}",
                style,
            )
        )
        elements.append(Spacer(1, 1.2 * mm))

    return elements


def create_capital_badge(pattern: str) -> Table:
    badge = Table(
        [
            [
                Paragraph(
                    f"Capital Allocation: {escape_paragraph_text(pattern)}",
                    BADGE_STYLE,
                )
            ]
        ],
        colWidths=[CONTENT_WIDTH],
        rowHeights=[12 * mm],
    )

    badge.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("BOX", (0, 0), (-1, -1), 0.5, NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return badge


# =====================================================================
# COMPANY TEARSHEET
# =====================================================================


def generate_tearsheet(ticker: str) -> Path:
    ticker = ticker.strip().upper()

    TEARSHEET_DIR.mkdir(parents=True, exist_ok=True)
    chart_dir = TEARSHEET_DIR / "_charts"
    chart_dir.mkdir(parents=True, exist_ok=True)

    data = load_company_data(ticker)
    company = data["company"]
    company_name = get_company_name(company, ticker)

    revenue_profit_chart = create_revenue_profit_chart(
        data["pnl"],
        chart_dir / f"{safe_filename(ticker)}_revenue_profit.png",
    )

    roe_roce_chart = create_roe_roce_chart(
        data["ratios"],
        chart_dir / f"{safe_filename(ticker)}_roe_roce.png",
    )

    balance_chart = create_balance_sheet_chart(
        data["balance"],
        chart_dir / f"{safe_filename(ticker)}_balance.png",
    )

    cashflow_chart = create_cashflow_waterfall(
        data["cashflow"],
        chart_dir / f"{safe_filename(ticker)}_cashflow.png",
    )

    pros, cons = load_pros_cons(ticker)
    capital_pattern = load_latest_capital_allocation(ticker)

    pdf_path = TEARSHEET_DIR / f"{safe_filename(ticker)}_tearsheet.pdf"

    frame = Frame(
        LEFT_MARGIN,
        BOTTOM_MARGIN,
        CONTENT_WIDTH,
        CONTENT_HEIGHT - 5 * mm,
        leftPadding=0,
        rightPadding=0,
        topPadding=28 * mm,
        bottomPadding=0,
        id="normal",
    )

    doc = BaseDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title=f"{company_name} ({ticker}) Tearsheet",
        author="Nifty100 Financial Analytics",
    )

    doc.addPageTemplates(
        [
            PageTemplate(
                id="tearsheet",
                frames=[frame],
                onPage=lambda canvas, doc: draw_header(
                    canvas, doc, company_name, ticker
                ),
                onPageEnd=draw_footer,
            )
        ]
    )

    story = []

    # PAGE 1
    story.append(Paragraph("Financial Snapshot", SECTION_STYLE))
    story.append(create_kpi_tiles(calculate_kpis(data)))
    story.append(Spacer(1, 4 * mm))

    if revenue_profit_chart:
        story.append(
            Image(
                str(revenue_profit_chart),
                width=CONTENT_WIDTH,
                height=59 * mm,
            )
        )
    else:
        story.append(
            Paragraph(
                "Revenue / Net Profit history unavailable.",
                BODY_STYLE,
            )
        )

    story.append(Spacer(1, 2 * mm))

    if roe_roce_chart:
        story.append(
            Image(
                str(roe_roce_chart),
                width=CONTENT_WIDTH,
                height=49 * mm,
            )
        )
    else:
        story.append(
            Paragraph(
                "ROE / ROCE history unavailable.",
                BODY_STYLE,
            )
        )

    story.append(PageBreak())

    # PAGE 2
    story.append(
        Paragraph(
            "Balance Sheet & Cash Flow",
            SECTION_STYLE,
        )
    )

    if balance_chart:
        story.append(
            Image(
                str(balance_chart),
                width=CONTENT_WIDTH,
                height=49 * mm,
            )
        )
    else:
        story.append(
            Paragraph(
                "Balance sheet composition unavailable.",
                BODY_STYLE,
            )
        )

    story.append(Spacer(1, 2 * mm))

    if cashflow_chart:
        story.append(
            Image(
                str(cashflow_chart),
                width=CONTENT_WIDTH,
                height=43 * mm,
            )
        )
    else:
        story.append(
            Paragraph(
                "Cash flow data unavailable.",
                BODY_STYLE,
            )
        )

    story.append(Spacer(1, 2.5 * mm))

    pros_elements = create_bullet_section("Pros", pros, PRO_STYLE)
    cons_elements = create_bullet_section("Cons", cons, CON_STYLE)

    pros_table = Table(
        [[pros_elements, cons_elements]],
        colWidths=[
            CONTENT_WIDTH / 2 - 3 * mm,
            CONTENT_WIDTH / 2 - 3 * mm,
        ],
    )

    pros_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("BOX", (0, 0), (0, 0), 0.4, colors.HexColor("#A7D7B4")),
                ("BOX", (1, 0), (1, 0), 0.4, colors.HexColor("#F2A6A6")),
                ("BACKGROUND", (0, 0), (0, 0), LIGHT_GREEN),
                ("BACKGROUND", (1, 0), (1, 0), LIGHT_RED),
            ]
        )
    )

    story.append(pros_table)
    story.append(Spacer(1, 3 * mm))
    story.append(create_capital_badge(capital_pattern))

    doc.build(story)

    return pdf_path


# =====================================================================
# DAY 33 VALIDATION
# =====================================================================


def test_five_companies() -> None:
    companies = [
        "TCS",
        "HDFCBANK",
        "RELIANCE",
        "SUNPHARMA",
        "TATASTEEL",
    ]

    print("\n" + "=" * 70)
    print("DAY 33 — TEARSHEET TEST")
    print("=" * 70)

    results = []

    for ticker in companies:
        try:
            path = generate_tearsheet(ticker)

            results.append(
                {
                    "ticker": ticker,
                    "status": "PASS",
                    "file": str(path),
                }
            )
            print(f"✓ {ticker:<12} PASS")

        except Exception as exc:  # noqa: BLE001
            results.append(
                {
                    "ticker": ticker,
                    "status": "FAIL",
                    "file": str(exc),
                }
            )
            print(f"✗ {ticker:<12} FAIL: {exc}")

    results_df = pd.DataFrame(results)
    TEST_RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    results_df.to_csv(TEST_RESULTS_FILE, index=False)

    failures = results_df[results_df["status"] == "FAIL"]

    print("-" * 70)
    print(f"Passed: {len(results_df) - len(failures)}")
    print(f"Failed: {len(failures)}")
    print(f"Validation report: {TEST_RESULTS_FILE}")


# =====================================================================
# DAY 34 BATCH TEARSHEETS
# =====================================================================


def batch_generate_tearsheets() -> tuple[pd.DataFrame, pd.DataFrame]:
    print("\n" + "=" * 70)
    print("DAY 34 — BATCH TEARSHEET GENERATION")
    print("=" * 70)

    companies = get_company_universe()

    results = []
    skipped = []

    for _, company_row in companies.iterrows():
        ticker = str(company_row.get("id", "")).strip().upper()

        if not ticker:
            continue

        try:
            data = load_company_data(ticker)
            year_count = get_tearsheet_year_count(data)

            if year_count < 3:
                skipped.append(
                    {
                        "ticker": ticker,
                        "reason": "Fewer than 3 years of usable P&L data",
                        "year_count": year_count,
                    }
                )
                print(f"SKIP {ticker:<12} usable_pnl_years={year_count}")
                continue

            path = generate_tearsheet(ticker)

            results.append(
                {
                    "ticker": ticker,
                    "status": "PASS",
                    "year_count": year_count,
                    "file": str(path),
                }
            )

            print(f"✓ {ticker:<12} PASS")

        except Exception as exc:  # noqa: BLE001
            results.append(
                {
                    "ticker": ticker,
                    "status": "FAIL",
                    "year_count": None,
                    "file": str(exc),
                }
            )
            print(f"✗ {ticker:<12} FAIL: {exc}")

    results_df = pd.DataFrame(results)
    skipped_df = pd.DataFrame(
        skipped,
        columns=["ticker", "reason", "year_count"],
    )

    SKIPPED_FILE.parent.mkdir(parents=True, exist_ok=True)
    skipped_df.to_csv(SKIPPED_FILE, index=False)
    results_df.to_csv(BATCH_RESULTS_FILE, index=False)

    # Verify only actual PDF files, excluding the _charts folder.
    pdf_count = len(list(TEARSHEET_DIR.glob("*_tearsheet.pdf")))

    expected = len(companies) - len(skipped_df)

    print("\n" + "-" * 70)
    print(f"Companies in universe : {len(companies)}")
    print(
        f"Generated successfully : {(results_df['status'] == 'PASS').sum() if not results_df.empty else 0}"
    )
    print(
        f"Generation failures    : {(results_df['status'] == 'FAIL').sum() if not results_df.empty else 0}"
    )
    print(f"Skipped (<3 years)     : {len(skipped_df)}")
    print(f"PDF files on disk      : {pdf_count}")
    print(f"Expected PDF count     : {expected}")
    print(f"Skipped log             : {SKIPPED_FILE}")

    if pdf_count == expected:
        print("✓ Batch tearsheet count validation PASSED")
    else:
        print("⚠ Batch tearsheet count validation FAILED")

    return results_df, skipped_df


# =====================================================================
# DAY 34 SECTOR REPORT
# =====================================================================


def get_sector_metric_values(
    ticker: str,
    company_data: dict,
) -> dict:
    pnl = normalize_year(company_data["pnl"])
    ratios = normalize_year(company_data["ratios"])

    revenue = latest_numeric_from_pnl(pnl, "sales")
    net_profit = latest_numeric_from_pnl(pnl, "net_profit")

    roe = latest_ratio(
        ratios,
        [
            "return_on_equity_pct",
            "roe",
            "roe_pct",
            "return_on_equity",
        ],
    )

    roce = latest_ratio(
        ratios,
        [
            "return_on_capital_employed_pct",
            "return_on_capital_employed",
            "roce",
            "roce_pct",
        ],
    )

    debt_equity = latest_ratio(
        ratios,
        [
            "debt_to_equity",
            "debt_equity",
            "debt_to_equity_ratio",
        ],
    )

    fcf = latest_fcf(company_data)

    # 8th metric: operating margin, if available.
    op_margin = latest_ratio(
        ratios,
        [
            "operating_profit_margin_pct",
            "operating_margin_pct",
            "operating_profit_margin",
            "opm",
        ],
    )

    if op_margin is None:
        latest = normalize_year(company_data["pnl"])
        if not latest.empty:
            latest = latest.sort_values("year_num").iloc[-1]
            op = safe_float(latest.get("operating_profit"))
            sales = safe_float(latest.get("sales"))
            if op is not None and sales not in (None, 0):
                op_margin = op / sales * 100

    return {
        "Ticker": ticker,
        "Revenue": revenue,
        "Net Profit": net_profit,
        "ROE": roe,
        "ROCE": roce,
        "Debt / Equity": debt_equity,
        "Free Cash Flow": fcf,
        "Operating Margin": op_margin,
        "Capital Allocation": load_latest_capital_allocation(ticker),
    }


def generate_sector_report(
    sector_name: str,
    companies: list[dict],
) -> Path:

    SECTOR_DIR.mkdir(parents=True, exist_ok=True)

    safe_sector = safe_filename(sector_name)
    pdf_path = SECTOR_DIR / f"{safe_sector}_report.pdf"

    records = []

    for company in companies:
        ticker = str(company.get("id", "")).strip().upper()
        if not ticker:
            continue

        try:
            data = load_company_data(ticker)
            metrics = get_sector_metric_values(ticker, data)
            metrics["Company"] = get_company_name(company, ticker)
            records.append(metrics)
        except Exception as exc:  # noqa: BLE001
            # Sector report should remain usable even if one company
            # cannot supply a metric row.
            print(f"⚠ {ticker:<12} sector metric skipped: {exc}")
            continue

    df = pd.DataFrame(records)

    frame = Frame(
        LEFT_MARGIN,
        BOTTOM_MARGIN,
        CONTENT_WIDTH,
        CONTENT_HEIGHT - 5 * mm,
        leftPadding=0,
        rightPadding=0,
        topPadding=28 * mm,
        bottomPadding=0,
        id="sector_frame",
    )

    doc = BaseDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title=f"{sector_name} Sector Report",
        author="Nifty100 Financial Analytics",
    )

    doc.addPageTemplates(
        [
            PageTemplate(
                id="sector",
                frames=[frame],
                onPage=lambda canvas, doc: draw_sector_header(canvas, doc, sector_name),
                onPageEnd=draw_footer,
            )
        ]
    )

    story = []

    story.append(
        Paragraph(
            f"{escape_paragraph_text(sector_name)} — Sector Summary",
            SECTION_STYLE,
        )
    )

    story.append(
        Paragraph(
            f"Companies covered: {len(df)}",
            BODY_STYLE,
        )
    )
    story.append(Spacer(1, 3 * mm))

    if df.empty:
        story.append(
            Paragraph(
                "No company data available for this sector.",
                BODY_STYLE,
            )
        )
        doc.build(story)
        return pdf_path

    numeric_columns = [
        "Revenue",
        "Net Profit",
        "ROE",
        "ROCE",
        "Debt / Equity",
        "Free Cash Flow",
        "Operating Margin",
    ]

    summary_rows = [["Metric", "Median"]]

    for metric in numeric_columns:
        median = pd.to_numeric(df[metric], errors="coerce").median()

        if pd.isna(median):
            value = "N/A"
        elif metric in {"ROE", "ROCE", "Operating Margin"}:
            value = format_percent(median)
        else:
            value = format_number(median)

        summary_rows.append([metric, value])

    story.append(
        wrapped_table(
            summary_rows,
            [CONTENT_WIDTH * 0.55, CONTENT_WIDTH * 0.45],
        )
    )

    story.append(Spacer(1, 5 * mm))
    story.append(
        Paragraph(
            "Company Comparison",
            SECTION_STYLE,
        )
    )

    company_rows = [
        [
            "Ticker",
            "Company",
            "Revenue",
            "Net Profit",
            "ROE",
            "ROCE",
            "D/E",
            "FCF",
            "Op. Margin",
        ]
    ]

    for _, row in df.sort_values("Ticker").iterrows():
        company_rows.append(
            [
                row["Ticker"],
                row["Company"],
                format_number(row["Revenue"]),
                format_number(row["Net Profit"]),
                format_percent(row["ROE"]),
                format_percent(row["ROCE"]),
                format_number(row["Debt / Equity"]),
                format_number(row["Free Cash Flow"]),
                format_percent(row["Operating Margin"]),
            ]
        )

    # Widths deliberately sum to CONTENT_WIDTH.
    widths = [
        15 * mm,
        47 * mm,
        22 * mm,
        22 * mm,
        16 * mm,
        16 * mm,
        16 * mm,
        22 * mm,
        22 * mm,
    ]

    # Scale widths if ReportLab's page width changes.
    total_width = sum(widths)
    scale = CONTENT_WIDTH / total_width
    widths = [w * scale for w in widths]

    story.append(
        wrapped_table(
            company_rows,
            widths,
        )
    )

    doc.build(story)
    return pdf_path


def batch_generate_sector_reports() -> pd.DataFrame:
    print("\n" + "=" * 70)
    print("DAY 34 — BATCH SECTOR REPORT GENERATION")
    print("=" * 70)

    companies_df = get_company_universe()

    # -------------------------------------------------------------
    # IMPORTANT:
    # `companies` does not contain sector information.
    # Sector is stored in `financial_ratios.broad_sector`.
    # -------------------------------------------------------------

    conn = get_connection()

    try:
        if not table_exists(conn, "financial_ratios"):
            raise ValueError(
                "financial_ratios table not found. Cannot determine company sectors."
            )

        sector_df = pd.read_sql_query(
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

    finally:
        conn.close()

    if sector_df.empty:
        raise ValueError("No broad_sector values found in financial_ratios.")

    # -------------------------------------------------------------
    # One company can have multiple yearly ratio rows.
    # We need one sector per company.
    # -------------------------------------------------------------

    sector_df["company_id"] = (
        sector_df["company_id"].astype(str).str.strip().str.upper()
    )

    sector_df["broad_sector"] = sector_df["broad_sector"].astype(str).str.strip()

    sector_df = sector_df[sector_df["broad_sector"].ne("")].copy()

    # Keep the first known sector for each company.
    sector_df = sector_df.drop_duplicates(subset=["company_id"])[
        ["company_id", "broad_sector"]
    ]

    # -------------------------------------------------------------
    # Join sector onto companies.
    # -------------------------------------------------------------

    companies_df["id"] = companies_df["id"].astype(str).str.strip().str.upper()

    companies_df = companies_df.merge(
        sector_df,
        left_on="id",
        right_on="company_id",
        how="left",
    )

    companies_df["broad_sector"] = (
        companies_df["broad_sector"].fillna("Unknown").astype(str).str.strip()
    )

    results = []

    # -------------------------------------------------------------
    # Generate one report per sector.
    # -------------------------------------------------------------

    for sector_name, group in companies_df.groupby(
        "broad_sector",
        dropna=False,
    ):
        sector = str(sector_name).strip() if pd.notna(sector_name) else "Unknown"

        try:
            company_records = group.to_dict("records")

            path = generate_sector_report(
                sector,
                company_records,
            )

            results.append(
                {
                    "sector": sector,
                    "company_count": len(group),
                    "status": "PASS",
                    "file": str(path),
                }
            )

            print(f"✓ {sector:<30} {len(group):>3} companies")

        except Exception as exc:  # noqa: BLE001
            results.append(
                {
                    "sector": sector,
                    "company_count": len(group),
                    "status": "FAIL",
                    "file": str(exc),
                }
            )

            print(f"✗ {sector:<30} FAIL: {exc}")

    results_df = pd.DataFrame(results)

    SECTOR_RESULTS_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    results_df.to_csv(
        SECTOR_RESULTS_FILE,
        index=False,
    )

    pdf_count = len(list(SECTOR_DIR.glob("*_report.pdf")))

    print("\n" + "-" * 70)
    print(f"Expected sectors : {len(results_df)}")
    print(f"Generated PDFs   : {pdf_count}")
    print(f"Results file     : {SECTOR_RESULTS_FILE}")

    if not results_df.empty and (results_df["status"] == "PASS").all():
        print("✓ Sector report generation PASSED")

    else:
        print("⚠ Some sector reports failed")

    return results_df


# =====================================================================
# MAIN
# =====================================================================


def main():
    print("=" * 70)
    print("DAY 34 — BATCH PDF REPORT GENERATION")
    print("=" * 70)

    print(f"Database : {DB_PATH}")
    print(f"Tearsheet: {TEARSHEET_DIR}")
    print(f"Sector   : {SECTOR_DIR}")

    # Keep Day 33 validation available before batch generation.
    print("\nRunning Day 33 five-company validation...")
    test_five_companies()

    batch_generate_tearsheets()
    batch_generate_sector_reports()

    print("\n" + "=" * 70)
    print("DAY 34 REPORT GENERATION COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()
