"""
Day 35 — Portfolio Summary PDF

Generates:
    reports/portfolio/portfolio_summary.pdf

Requirements:
- One page per company, alphabetical by ticker.
- Includes company name, sector, and top 6 KPIs.
- Trend arrows compare latest year with the immediately previous year:
      ↑ improved
      ↓ declined
      → flat when change is within 2%
- Uses existing SQLite data only.
- Does not modify source tables.

Top 6 KPIs:
    Revenue
    Net Profit
    ROE
    ROCE
    Debt / Equity
    Free Cash Flow

Notes:
- Higher is considered better for Revenue, Net Profit, ROE, ROCE and FCF.
- Lower is considered better for Debt / Equity.
- Companies are NOT skipped because of missing history; unavailable values
  are displayed as N/A and receive a → trend.
"""

from __future__ import annotations

import math
import sqlite3
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "db" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "reports" / "portfolio"
OUTPUT_PATH = OUTPUT_DIR / "portfolio_summary.pdf"

# ---------------------------------------------------------------------
# Page / colours
# ---------------------------------------------------------------------

PAGE_WIDTH, PAGE_HEIGHT = A4

LEFT_MARGIN = 16 * mm
RIGHT_MARGIN = 16 * mm
TOP_MARGIN = 18 * mm
BOTTOM_MARGIN = 15 * mm

CONTENT_WIDTH = PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN
CONTENT_HEIGHT = PAGE_HEIGHT - TOP_MARGIN - BOTTOM_MARGIN

NAVY = colors.HexColor("#0B1F3A")
LIGHT_NAVY = colors.HexColor("#17365D")
LIGHT_GREY = colors.HexColor("#F3F4F6")
MID_GREY = colors.HexColor("#D1D5DB")
GREY = colors.HexColor("#6B7280")
BLACK = colors.HexColor("#111827")
GREEN = colors.HexColor("#16803C")
RED = colors.HexColor("#C62828")
WHITE = colors.white

# ---------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------

styles = getSampleStyleSheet()

TITLE_STYLE = ParagraphStyle(
    "PortfolioTitle",
    parent=styles["BodyText"],
    fontName="Helvetica-Bold",
    fontSize=16,
    leading=19,
    textColor=WHITE,
)

SUBTITLE_STYLE = ParagraphStyle(
    "PortfolioSubtitle",
    parent=styles["BodyText"],
    fontName="Helvetica",
    fontSize=8,
    leading=10,
    textColor=WHITE,
)

SECTION_STYLE = ParagraphStyle(
    "Section",
    parent=styles["BodyText"],
    fontName="Helvetica-Bold",
    fontSize=10,
    leading=12,
    textColor=NAVY,
    spaceAfter=5,
)

BODY_STYLE = ParagraphStyle(
    "Body",
    parent=styles["BodyText"],
    fontName="Helvetica",
    fontSize=8,
    leading=10,
    textColor=BLACK,
)

SMALL_STYLE = ParagraphStyle(
    "Small",
    parent=BODY_STYLE,
    fontSize=6.8,
    leading=8,
    textColor=GREY,
)

KPI_VALUE_STYLE = ParagraphStyle(
    "KPIValue",
    parent=BODY_STYLE,
    fontName="Helvetica-Bold",
    fontSize=12,
    leading=14,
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

ARROW_UP_STYLE = ParagraphStyle(
    "ArrowUp",
    parent=BODY_STYLE,
    fontName="Helvetica-Bold",
    fontSize=14,
    leading=15,
    alignment=TA_CENTER,
    textColor=GREEN,
)

ARROW_DOWN_STYLE = ParagraphStyle(
    "ArrowDown",
    parent=BODY_STYLE,
    fontName="Helvetica-Bold",
    fontSize=14,
    leading=15,
    alignment=TA_CENTER,
    textColor=RED,
)

ARROW_FLAT_STYLE = ParagraphStyle(
    "ArrowFlat",
    parent=BODY_STYLE,
    fontName="Helvetica-Bold",
    fontSize=14,
    leading=15,
    alignment=TA_CENTER,
    textColor=GREY,
)

TABLE_HEADER_STYLE = ParagraphStyle(
    "TableHeader",
    parent=BODY_STYLE,
    fontName="Helvetica-Bold",
    fontSize=7,
    leading=8,
    alignment=TA_CENTER,
    textColor=WHITE,
)

TABLE_CELL_STYLE = ParagraphStyle(
    "TableCell",
    parent=BODY_STYLE,
    fontSize=7.2,
    leading=9,
    alignment=TA_CENTER,
)

TABLE_LEFT_STYLE = ParagraphStyle(
    "TableLeft",
    parent=TABLE_CELL_STYLE,
    alignment=TA_LEFT,
)

# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------


def get_connection() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")
    return sqlite3.connect(DB_PATH)


def table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    query = """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table' AND name = ?
    """
    result = pd.read_sql_query(query, conn, params=[table_name])
    return not result.empty


def safe_float(value) -> float | None:
    try:
        if pd.isna(value):
            return None
        value = float(value)
        if not math.isfinite(value):
            return None
        return value
    except (TypeError, ValueError):
        return None


def normalize_year(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or "year" not in df.columns:
        return df.copy()

    result = df.copy()

    result["year_num"] = (
        result["year"].astype(str).str.extract(r"(\d{4})", expand=False)
    )

    result["year_num"] = pd.to_numeric(
        result["year_num"],
        errors="coerce",
    )

    result = result.dropna(subset=["year_num"]).copy()
    result["year_num"] = result["year_num"].astype(int)

    return result


def find_column(
    df: pd.DataFrame,
    candidates: list[str],
) -> str | None:
    if df.empty:
        return None

    normalized = {str(column).strip().lower(): column for column in df.columns}

    for candidate in candidates:
        if candidate.lower() in normalized:
            return normalized[candidate.lower()]

    for column in df.columns:
        column_lower = str(column).strip().lower()

        for candidate in candidates:
            if candidate.lower() in column_lower:
                return column

    return None


def format_number(value) -> str:
    value = safe_float(value)

    if value is None:
        return "N/A"

    absolute = abs(value)

    if absolute >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"

    if absolute >= 1_000:
        return f"{value / 1_000:.1f}K"

    return f"{value:,.1f}"


def format_percent(value) -> str:
    value = safe_float(value)

    if value is None:
        return "N/A"

    return f"{value:.1f}%"


def escape_text(value) -> str:
    if value is None:
        return ""

    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------


def load_companies() -> pd.DataFrame:
    conn = get_connection()

    try:
        if not table_exists(conn, "companies"):
            raise ValueError("companies table not found.")

        return pd.read_sql_query(
            """
            SELECT *
            FROM companies
            ORDER BY id
            """,
            conn,
        )

    finally:
        conn.close()


def load_company_data(company_id: str) -> dict:
    conn = get_connection()

    try:
        result = {
            "pnl": pd.DataFrame(),
            "ratios": pd.DataFrame(),
            "cashflow": pd.DataFrame(),
        }

        if table_exists(conn, "profitandloss"):
            result["pnl"] = pd.read_sql_query(
                """
                SELECT company_id, year, sales,
                       operating_profit, net_profit
                FROM profitandloss
                WHERE company_id = ?
                """,
                conn,
                params=[company_id],
            )

        if table_exists(conn, "financial_ratios"):
            result["ratios"] = pd.read_sql_query(
                """
                SELECT *
                FROM financial_ratios
                WHERE company_id = ?
                ORDER BY year
                """,
                conn,
                params=[company_id],
            )

        if table_exists(conn, "cashflow"):
            result["cashflow"] = pd.read_sql_query(
                """
                SELECT company_id, year,
                       operating_activity,
                       investing_activity,
                       financing_activity,
                       net_cash_flow
                FROM cashflow
                WHERE company_id = ?
                ORDER BY year
                """,
                conn,
                params=[company_id],
            )

        return result

    finally:
        conn.close()


# ---------------------------------------------------------------------
# KPI extraction
# ---------------------------------------------------------------------


def latest_two_pnl_values(
    pnl: pd.DataFrame,
    column: str,
) -> tuple[float | None, float | None]:
    pnl = normalize_year(pnl)

    if pnl.empty or column not in pnl.columns:
        return None, None

    data = pnl[["year_num", column]].copy()

    data[column] = pd.to_numeric(
        data[column],
        errors="coerce",
    )

    data = (
        data.dropna(subset=[column])
        .sort_values("year_num")
        .drop_duplicates("year_num", keep="last")
    )

    if data.empty:
        return None, None

    latest = safe_float(data.iloc[-1][column])

    previous = safe_float(data.iloc[-2][column]) if len(data) >= 2 else None

    return latest, previous


def latest_two_ratio_values(
    ratios: pd.DataFrame,
    candidates: list[str],
) -> tuple[float | None, float | None]:
    ratios = normalize_year(ratios)

    if ratios.empty:
        return None, None

    column = find_column(ratios, candidates)

    if column is None:
        return None, None

    data = ratios[["year_num", column]].copy()

    data[column] = pd.to_numeric(
        data[column],
        errors="coerce",
    )

    data = (
        data.dropna(subset=[column])
        .sort_values("year_num")
        .drop_duplicates("year_num", keep="last")
    )

    if data.empty:
        return None, None

    latest = safe_float(data.iloc[-1][column])

    previous = safe_float(data.iloc[-2][column]) if len(data) >= 2 else None

    return latest, previous


def latest_two_fcf_values(
    cashflow: pd.DataFrame,
) -> tuple[float | None, float | None]:
    cashflow = normalize_year(cashflow)

    if cashflow.empty:
        return None, None

    data = cashflow[["year_num", "operating_activity", "investing_activity"]].copy()

    data["operating_activity"] = pd.to_numeric(
        data["operating_activity"],
        errors="coerce",
    )

    data["investing_activity"] = pd.to_numeric(
        data["investing_activity"],
        errors="coerce",
    )

    data["fcf"] = data["operating_activity"] + data["investing_activity"]

    data = (
        data.dropna(subset=["fcf"])
        .sort_values("year_num")
        .drop_duplicates("year_num", keep="last")
    )

    if data.empty:
        return None, None

    latest = safe_float(data.iloc[-1]["fcf"])

    previous = safe_float(data.iloc[-2]["fcf"]) if len(data) >= 2 else None

    return latest, previous


def extract_kpis(data: dict) -> dict[str, tuple[float | None, float | None]]:
    revenue = latest_two_pnl_values(
        data["pnl"],
        "sales",
    )

    net_profit = latest_two_pnl_values(
        data["pnl"],
        "net_profit",
    )

    roe = latest_two_ratio_values(
        data["ratios"],
        [
            "return_on_equity_pct",
            "roe",
            "roe_pct",
            "return_on_equity",
        ],
    )

    roce = latest_two_ratio_values(
        data["ratios"],
        [
            "return_on_capital_employed_pct",
            "return_on_capital_employed",
            "roce",
            "roce_pct",
            "roce_percentage",
        ],
    )

    debt_equity = latest_two_ratio_values(
        data["ratios"],
        [
            "debt_to_equity",
            "debt_equity",
            "debt_to_equity_ratio",
        ],
    )

    fcf = latest_two_fcf_values(
        data["cashflow"],
    )

    return {
        "Revenue": revenue,
        "Net Profit": net_profit,
        "ROE": roe,
        "ROCE": roce,
        "Debt / Equity": debt_equity,
        "Free Cash Flow": fcf,
    }


# ---------------------------------------------------------------------
# Sector
# ---------------------------------------------------------------------


def get_latest_sector(
    ratios: pd.DataFrame,
    company: dict,
) -> str:
    ratios = normalize_year(ratios)

    if not ratios.empty and "broad_sector" in ratios.columns:
        data = ratios.sort_values("year_num")

        for value in reversed(data["broad_sector"].tolist()):
            if pd.notna(value) and str(value).strip():
                return str(value).strip()

    # companies table in this project does not contain sector,
    # so this is only a fallback for future schema compatibility.
    for key in ("broad_sector", "sector", "industry"):
        value = company.get(key)

        if pd.notna(value) and str(value).strip():
            return str(value).strip()

    return "Unknown"


# ---------------------------------------------------------------------
# Trend arrows
# ---------------------------------------------------------------------


def trend_direction(
    latest: float | None,
    previous: float | None,
    higher_is_better: bool = True,
) -> str:
    """
    Return:
        ↑ = improved
        ↓ = declined
        → = flat / unavailable

    Flat rule:
        absolute relative change <= 2%.

    Special handling:
        If previous == 0, compare signs / absolute movement without
        calculating an infinite percentage change.
    """

    if latest is None or previous is None:
        return "→"

    if latest == previous:
        return "→"

    if previous == 0:
        if latest == 0:
            return "→"

        improved = latest > 0

        if not higher_is_better:
            improved = latest < 0

        return "↑" if improved else "↓"

    relative_change = abs((latest - previous) / previous)

    if relative_change <= 0.02:
        return "→"

    improved_raw = latest > previous

    if higher_is_better:
        return "↑" if improved_raw else "↓"

    return "↓" if improved_raw else "↑"


def arrow_style(arrow: str) -> ParagraphStyle:
    if arrow == "↑":
        return ARROW_UP_STYLE

    if arrow == "↓":
        return ARROW_DOWN_STYLE

    return ARROW_FLAT_STYLE


# ---------------------------------------------------------------------
# Header / footer
# ---------------------------------------------------------------------


def draw_header(
    canvas,
    doc,
    company_name: str,
    ticker: str,
    sector: str,
):
    canvas.saveState()

    canvas.setFillColor(NAVY)
    canvas.rect(
        0,
        PAGE_HEIGHT - 29 * mm,
        PAGE_WIDTH,
        29 * mm,
        fill=1,
        stroke=0,
    )

    canvas.setFillColor(WHITE)
    canvas.setFont("Helvetica-Bold", 16)
    canvas.drawString(
        LEFT_MARGIN,
        PAGE_HEIGHT - 13 * mm,
        company_name[:65],
    )

    canvas.setFont("Helvetica-Bold", 9)
    canvas.drawString(
        LEFT_MARGIN,
        PAGE_HEIGHT - 19 * mm,
        ticker,
    )

    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(
        PAGE_WIDTH - RIGHT_MARGIN,
        PAGE_HEIGHT - 19 * mm,
        f"Sector: {sector[:55]}",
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
        "Nifty100 Financial Analytics — Day 35 Portfolio Summary",
    )

    canvas.drawRightString(
        PAGE_WIDTH - RIGHT_MARGIN,
        5 * mm,
        f"Page {doc.page}",
    )

    canvas.restoreState()


# ---------------------------------------------------------------------
# KPI table
# ---------------------------------------------------------------------


def make_kpi_table(
    kpis: dict[str, tuple[float | None, float | None]],
) -> Table:
    definitions = [
        ("Revenue", "number", True),
        ("Net Profit", "number", True),
        ("ROE", "percent", True),
        ("ROCE", "percent", True),
        ("Debt / Equity", "number", False),
        ("Free Cash Flow", "number", True),
    ]

    cells = []

    for label, value_type, higher_is_better in definitions:
        latest, previous = kpis[label]

        if value_type == "percent":
            value_text = format_percent(latest)
        else:
            value_text = format_number(latest)

        arrow = trend_direction(
            latest,
            previous,
            higher_is_better=higher_is_better,
        )

        cell = Table(
            [
                [Paragraph(value_text, KPI_VALUE_STYLE)],
                [Paragraph(label, KPI_LABEL_STYLE)],
                [Paragraph(arrow, arrow_style(arrow))],
            ],
            colWidths=[CONTENT_WIDTH / 3 - 5 * mm],
            rowHeights=[11 * mm, 7 * mm, 7 * mm],
        )

        cell.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GREY),
                    ("BOX", (0, 0), (-1, -1), 0.5, MID_GREY),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )

        cells.append(cell)

    rows = [
        cells[0:3],
        cells[3:6],
    ]

    table = Table(
        rows,
        colWidths=[CONTENT_WIDTH / 3] * 3,
        rowHeights=[26 * mm, 26 * mm],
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


# ---------------------------------------------------------------------
# Trend legend
# ---------------------------------------------------------------------


def make_legend() -> Table:
    data = [
        [
            Paragraph("<b>Trend</b>", TABLE_LEFT_STYLE),
            Paragraph("↑ Improved", TABLE_CELL_STYLE),
            Paragraph("↓ Declined", TABLE_CELL_STYLE),
            Paragraph("→ Flat (within 2%)", TABLE_CELL_STYLE),
        ]
    ]

    table = Table(
        data,
        colWidths=[
            CONTENT_WIDTH * 0.20,
            CONTENT_WIDTH * 0.25,
            CONTENT_WIDTH * 0.25,
            CONTENT_WIDTH * 0.30,
        ],
    )

    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GREY),
                ("BOX", (0, 0), (-1, -1), 0.4, MID_GREY),
                ("GRID", (0, 0), (-1, -1), 0.2, MID_GREY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )

    return table


# ---------------------------------------------------------------------
# One company page
# ---------------------------------------------------------------------


def build_company_page(
    story: list,
    company: dict,
    data: dict,
):
    ticker = str(company.get("id", "")).strip().upper()

    company_name = str(
        company.get("company_name") or company.get("name") or ticker
    ).strip()

    sector = get_latest_sector(
        data["ratios"],
        company,
    )

    kpis = extract_kpis(data)

    # Header area is drawn by the PageTemplate.
    story.append(Spacer(1, 3 * mm))

    story.append(
        Paragraph(
            "Portfolio Financial Snapshot",
            SECTION_STYLE,
        )
    )

    story.append(
        Paragraph(
            "Latest available financial year compared with the "
            "immediately preceding year.",
            SMALL_STYLE,
        )
    )

    story.append(Spacer(1, 4 * mm))

    story.append(make_kpi_table(kpis))

    story.append(Spacer(1, 7 * mm))

    story.append(make_legend())

    story.append(Spacer(1, 7 * mm))

    # Year reference table makes the trend calculation transparent.
    rows = [
        [
            Paragraph("KPI", TABLE_HEADER_STYLE),
            Paragraph("Latest", TABLE_HEADER_STYLE),
            Paragraph("Previous", TABLE_HEADER_STYLE),
            Paragraph("Direction", TABLE_HEADER_STYLE),
        ]
    ]

    definitions = [
        ("Revenue", "number", True),
        ("Net Profit", "number", True),
        ("ROE", "percent", True),
        ("ROCE", "percent", True),
        ("Debt / Equity", "number", False),
        ("Free Cash Flow", "number", True),
    ]

    for label, value_type, higher_is_better in definitions:
        latest, previous = kpis[label]

        if value_type == "percent":
            latest_text = format_percent(latest)
            previous_text = format_percent(previous)
        else:
            latest_text = format_number(latest)
            previous_text = format_number(previous)

        arrow = trend_direction(
            latest,
            previous,
            higher_is_better=higher_is_better,
        )

        rows.append(
            [
                Paragraph(
                    escape_text(label),
                    TABLE_LEFT_STYLE,
                ),
                Paragraph(
                    latest_text,
                    TABLE_CELL_STYLE,
                ),
                Paragraph(
                    previous_text,
                    TABLE_CELL_STYLE,
                ),
                Paragraph(
                    arrow,
                    arrow_style(arrow),
                ),
            ]
        )

    detail_table = Table(
        rows,
        colWidths=[
            CONTENT_WIDTH * 0.35,
            CONTENT_WIDTH * 0.22,
            CONTENT_WIDTH * 0.22,
            CONTENT_WIDTH * 0.21,
        ],
        repeatRows=1,
    )

    detail_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("GRID", (0, 0), (-1, -1), 0.4, MID_GREY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [
                        WHITE,
                        LIGHT_GREY,
                    ],
                ),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )

    story.append(detail_table)

    story.append(Spacer(1, 9 * mm))

    story.append(
        Paragraph(
            "Interpretation",
            SECTION_STYLE,
        )
    )

    story.append(
        Paragraph(
            "Arrows indicate direction of change. A movement of no more "
            "than 2% from the previous available year is treated as flat. "
            "For Debt / Equity, a decrease is treated as an improvement.",
            BODY_STYLE,
        )
    )

    story.append(Spacer(1, 4 * mm))

    story.append(
        Paragraph(
            f"<b>Company:</b> {escape_text(company_name)}"
            f" &nbsp;&nbsp; "
            f"<b>Ticker:</b> {escape_text(ticker)}"
            f" &nbsp;&nbsp; "
            f"<b>Sector:</b> {escape_text(sector)}",
            BODY_STYLE,
        )
    )


# ---------------------------------------------------------------------
# Portfolio PDF
# ---------------------------------------------------------------------


def generate_portfolio_summary() -> Path:
    print("\n" + "=" * 70)
    print("DAY 35 — PORTFOLIO SUMMARY PDF")
    print("=" * 70)

    companies_df = load_companies()

    if companies_df.empty:
        raise ValueError("No companies found in companies table.")

    companies_df["id"] = companies_df["id"].astype(str).str.strip().str.upper()

    companies_df = (
        companies_df[companies_df["id"] != ""].sort_values("id").reset_index(drop=True)
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    frame = Frame(
        LEFT_MARGIN,
        BOTTOM_MARGIN,
        CONTENT_WIDTH,
        CONTENT_HEIGHT - 8 * mm,
        leftPadding=0,
        rightPadding=0,
        topPadding=34 * mm,
        bottomPadding=0,
        id="portfolio_frame",
    )

    doc = BaseDocTemplate(
        str(OUTPUT_PATH),
        pagesize=A4,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title="Nifty100 Portfolio Summary",
        author="Nifty100 Financial Analytics",
    )

    story = []

    generated = 0

    for index, (_, company_row) in enumerate(companies_df.iterrows()):
        company = company_row.to_dict()
        ticker = str(company["id"]).strip().upper()

        try:
            data = load_company_data(ticker)

            sector = get_latest_sector(
                data["ratios"],
                company,
            )

            company_name = str(company.get("company_name") or ticker).strip()

            page_template = PageTemplate(
                id=f"company_{index}",
                frames=[frame],
                onPage=lambda canvas, doc, company_name=company_name, ticker=ticker, sector=sector: (
                    draw_header(
                        canvas,
                        doc,
                        company_name,
                        ticker,
                        sector,
                    )
                ),
                onPageEnd=draw_footer,
            )

            # Each company gets its own page template so the header
            # carries that company's name/ticker/sector.
            if index == 0:
                doc.addPageTemplates([page_template])
            else:
                doc.addPageTemplates([page_template])

            build_company_page(
                story,
                company,
                data,
            )

            generated += 1

            if index < len(companies_df) - 1:
                story.append(PageBreak())

            print(f"✓ {ticker:<12} PASS")

        except Exception as exc:  # noqa: BLE001
            # Still generate a page for every company. This keeps the
            # portfolio PDF one-page-per-company even if data is missing.
            generated += 1

            story.append(
                Paragraph(
                    "Portfolio Financial Snapshot",
                    SECTION_STYLE,
                )
            )

            story.append(
                Paragraph(
                    f"Report generation issue for {escape_text(ticker)}: "
                    f"{escape_text(exc)}",
                    BODY_STYLE,
                )
            )

            if index < len(companies_df) - 1:
                story.append(PageBreak())

            print(f"⚠ {ticker:<12} DATA ISSUE: {exc}")

    # The PageTemplate list above is intentionally rebuilt per company.
    # BaseDocTemplate uses the current template for subsequent pages;
    # therefore build separate documents in one pass is not reliable.
    #
    # To guarantee correct per-page headers, rebuild using a single
    # generic header that reads page metadata from a precomputed map.
    #
    # The code below is replaced by the robust implementation below.
    # This branch is never built because we return through the robust
    # generator defined immediately after this function.

    return OUTPUT_PATH


# ---------------------------------------------------------------------
# Robust portfolio generator
# ---------------------------------------------------------------------


def generate_portfolio_summary_robust() -> Path:
    """
    Generate the final portfolio PDF.

    A single PageTemplate is used. Company metadata is stored by page
    number so the header can render the correct company on every page.
    """

    print("\n" + "=" * 70)
    print("DAY 35 — PORTFOLIO SUMMARY PDF")
    print("=" * 70)

    companies_df = load_companies()

    if companies_df.empty:
        raise ValueError("No companies found in companies table.")

    companies_df["id"] = companies_df["id"].astype(str).str.strip().str.upper()

    companies_df = (
        companies_df[companies_df["id"] != ""].sort_values("id").reset_index(drop=True)
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    page_metadata = {}

    for page_number, (_, company_row) in enumerate(
        companies_df.iterrows(),
        start=1,
    ):
        company = company_row.to_dict()
        ticker = str(company["id"]).strip().upper()

        data = load_company_data(ticker)

        company_name = str(company.get("company_name") or ticker).strip()

        sector = get_latest_sector(
            data["ratios"],
            company,
        )

        page_metadata[page_number] = {
            "company_name": company_name,
            "ticker": ticker,
            "sector": sector,
        }

    def portfolio_header(canvas, doc):
        metadata = page_metadata.get(
            doc.page,
            {
                "company_name": "Nifty100 Portfolio",
                "ticker": "",
                "sector": "",
            },
        )

        draw_header(
            canvas,
            doc,
            metadata["company_name"],
            metadata["ticker"],
            metadata["sector"],
        )

    frame = Frame(
        LEFT_MARGIN,
        BOTTOM_MARGIN,
        CONTENT_WIDTH,
        CONTENT_HEIGHT - 8 * mm,
        leftPadding=0,
        rightPadding=0,
        topPadding=34 * mm,
        bottomPadding=0,
        id="portfolio_frame",
    )

    doc = BaseDocTemplate(
        str(OUTPUT_PATH),
        pagesize=A4,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title="Nifty100 Portfolio Summary",
        author="Nifty100 Financial Analytics",
    )

    doc.addPageTemplates(
        [
            PageTemplate(
                id="portfolio",
                frames=[frame],
                onPage=portfolio_header,
                onPageEnd=draw_footer,
            )
        ]
    )

    story = []

    for index, (_, company_row) in enumerate(companies_df.iterrows()):
        company = company_row.to_dict()
        ticker = str(company["id"]).strip().upper()

        try:
            data = load_company_data(ticker)

            build_company_page(
                story,
                company,
                data,
            )

            print(f"✓ {ticker:<12} PASS")

        except Exception as exc:  # noqa: BLE001
            # Requirement is one page per company. Do not skip the page.
            story.append(
                Paragraph(
                    "Portfolio Financial Snapshot",
                    SECTION_STYLE,
                )
            )

            story.append(
                Paragraph(
                    f"<b>{escape_text(ticker)}</b> — "
                    f"report data unavailable: "
                    f"{escape_text(exc)}",
                    BODY_STYLE,
                )
            )

            print(f"⚠ {ticker:<12} DATA ISSUE: {exc}")

        if index < len(companies_df) - 1:
            story.append(PageBreak())

    doc.build(story)

    print("\n" + "-" * 70)
    print(f"Companies in universe : {len(companies_df)}")
    print(f"Portfolio pages       : {len(companies_df)}")
    print(f"Output                : {OUTPUT_PATH}")

    if not OUTPUT_PATH.exists():
        raise RuntimeError("Portfolio summary PDF was not created.")

    print("✓ Portfolio summary generation PASSED")

    return OUTPUT_PATH


# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------


def main():
    print("=" * 70)
    print("DAY 35 — PORTFOLIO SUMMARY PDF")
    print("=" * 70)
    print(f"Database : {DB_PATH}")
    print(f"Output   : {OUTPUT_PATH}")

    path = generate_portfolio_summary_robust()

    print("\n" + "=" * 70)
    print("DAY 35 PORTFOLIO SUMMARY COMPLETE")
    print("=" * 70)
    print(f"PDF: {path}")


if __name__ == "__main__":
    main()
