from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = PROJECT_ROOT / "docs" / "analyst_guide.pdf"

OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

styles = getSampleStyleSheet()

TITLE = ParagraphStyle(
    "GuideTitle",
    parent=styles["Title"],
    fontName="Helvetica-Bold",
    fontSize=23,
    leading=28,
    alignment=TA_CENTER,
    textColor=colors.HexColor("#0B1F3A"),
    spaceAfter=12,
)

SUBTITLE = ParagraphStyle(
    "GuideSubtitle",
    parent=styles["Normal"],
    fontSize=11,
    leading=15,
    alignment=TA_CENTER,
    textColor=colors.HexColor("#4B5563"),
    spaceAfter=16,
)

H1 = ParagraphStyle(
    "GuideH1",
    parent=styles["Heading1"],
    fontName="Helvetica-Bold",
    fontSize=17,
    leading=21,
    textColor=colors.HexColor("#0B1F3A"),
    spaceAfter=10,
)

H2 = ParagraphStyle(
    "GuideH2",
    parent=styles["Heading2"],
    fontName="Helvetica-Bold",
    fontSize=12,
    leading=15,
    textColor=colors.HexColor("#17365D"),
    spaceBefore=7,
    spaceAfter=6,
)

BODY = ParagraphStyle(
    "GuideBody",
    parent=styles["BodyText"],
    fontSize=9.2,
    leading=13,
    textColor=colors.HexColor("#111827"),
    spaceAfter=7,
)

BULLET = ParagraphStyle(
    "GuideBullet",
    parent=BODY,
    leftIndent=13,
    firstLineIndent=-7,
    spaceAfter=4,
)

CODE = ParagraphStyle(
    "GuideCode",
    parent=styles["Code"],
    fontName="Courier",
    fontSize=7.7,
    leading=10,
    backColor=colors.HexColor("#F3F4F6"),
    borderPadding=6,
    spaceBefore=4,
    spaceAfter=8,
)

NOTE = ParagraphStyle(
    "GuideNote",
    parent=BODY,
    leftIndent=8,
    rightIndent=8,
    backColor=colors.HexColor("#F3F4F6"),
    borderPadding=7,
)


def p(text, style=BODY):
    return Paragraph(text, style)


def bullet(text):
    return Paragraph(f"• {text}", BULLET)


def code(text):
    return Paragraph(
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", "<br/>"),
        CODE,
    )


def footer(canvas, doc):
    canvas.saveState()

    width, _ = A4

    canvas.setStrokeColor(colors.HexColor("#D1D5DB"))
    canvas.line(
        16 * mm,
        11 * mm,
        width - 16 * mm,
        11 * mm,
    )

    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#6B7280"))

    canvas.drawString(
        16 * mm,
        6.5 * mm,
        "Nifty100 Financial Analytics — Analyst Guide",
    )

    canvas.drawRightString(
        width - 16 * mm,
        6.5 * mm,
        f"Page {doc.page}",
    )

    canvas.restoreState()


def build_table(rows):
    table = Table(
        rows,
        colWidths=[55 * mm, 105 * mm],
    )

    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F3F4F6")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#D1D5DB")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    return table


def page(story, title, paragraphs, bullets=None, page_break=False):
    """Add a documentation section and optionally start a new page."""
    if page_break:
        story.append(PageBreak())

    story.append(p(title, H1))

    for text in paragraphs:
        story.append(p(text))

    if bullets:
        for item in bullets:
            story.append(bullet(item))


def build_document():
    story = []

    # ---------------------------------------------------------------
    # Cover
    # ---------------------------------------------------------------

    story.extend(
        [
            Spacer(1, 35 * mm),
            p("Nifty100 Financial Analytics", TITLE),
            p(
                "Analyst Guide",
                ParagraphStyle(
                    "CoverSubtitle",
                    parent=TITLE,
                    fontSize=20,
                    leading=24,
                ),
            ),
            p(
                "Streamlit Dashboard • Screener • Financial Analytics "
                "• PDF Reports • FastAPI",
                SUBTITLE,
            ),
            Spacer(1, 15 * mm),
            build_table(
                [
                    [p("<b>Purpose</b>"), p("Practical operating guide for analysts using the Nifty100 analytics application.")],
                    [p("<b>Database</b>"), p("SQLite database: <b>data/db/nifty100.db</b>.")],
                    [p("<b>Dashboard</b>"), p("Streamlit application, normally running on port <b>8501</b>.")],
                    [p("<b>API</b>"), p("FastAPI application, normally running on port <b>8000</b>.")],
                    [p("<b>Reports</b>"), p("PDF tearsheets and portfolio reports generated from the existing database.")],
                ]
            ),
            Spacer(1, 20 * mm),
            p(
                "Day 44 Documentation | Nifty100 Financial Analytics",
                SUBTITLE,
            ),
            PageBreak(),
        ]
    )

    # ---------------------------------------------------------------
    # 1
    # ---------------------------------------------------------------

    page(
        story,
        "1. System Overview",
        [
            "The Nifty100 Financial Analytics project combines a SQLite data foundation, financial KPI calculations, screening logic, peer analysis, clustering, NLP-based pros and cons, portfolio analytics, PDF reporting, a Streamlit dashboard and a FastAPI service.",
            "The recommended analyst workflow is to begin with screening, inspect shortlisted companies, compare peers, review valuation and cash-flow characteristics, and finally generate a static report when required.",
        ],
        [
            "<b>Data foundation:</b> SQLite database containing normalized financial and market data.",
            "<b>Analytics:</b> ratios, CAGR calculations, cash-flow KPIs, screening and portfolio analytics.",
            "<b>Dashboard:</b> interactive Streamlit interface.",
            "<b>API:</b> FastAPI endpoints under /api/v1.",
            "<b>Reporting:</b> company tearsheets and portfolio PDF reports.",
        ],
    )

    # ---------------------------------------------------------------
    # 2
    # ---------------------------------------------------------------

    page(
        story,
        "2. Starting the Applications",
        [
            "Run commands from the project root after activating the project's virtual environment.",
        ],
        [
            "Open PowerShell in the project directory.",
            "Activate the virtual environment.",
            "Start FastAPI when API functionality is required.",
            "Start Streamlit in a second terminal.",
            "Keep both terminals open while using the applications.",
        ],
    )

    story.append(p("Start Streamlit", H2))
    story.append(code("streamlit run src/dashboard/app.py"))
    story.append(p("The dashboard is normally available at http://localhost:8501.", NOTE))

    story.append(p("Start FastAPI", H2))
    story.append(code("uvicorn src.api.main:app --reload --port 8000"))
    story.append(
        p(
            "The API is normally available at http://127.0.0.1:8000.",
            NOTE,
        )
    )

    story.append(p("Health check", H2))
    story.append(
        code(
            "curl http://127.0.0.1:8000/api/v1/health"
        )
    )

    story.append(PageBreak())

    # ---------------------------------------------------------------
    # 3
    # ---------------------------------------------------------------

    page(
        story,
        "3. Streamlit Dashboard Navigation",
        [
            "The Streamlit dashboard is the primary interactive workspace for analysts. Use the navigation controls to move between company-level, screening, peer, sector, portfolio and valuation views.",
        ],
        [
            "<b>Home / Overview:</b> understand the available analytical sections.",
            "<b>Company Profile:</b> inspect one ticker in depth.",
            "<b>Screener:</b> filter the investment universe.",
            "<b>Peer Analysis:</b> compare a company with relevant peers.",
            "<b>Sector Analysis:</b> review sector-level statistics.",
            "<b>Portfolio:</b> inspect portfolio-level information.",
            "<b>Valuation:</b> review valuation metrics and summaries.",
            "<b>Reports:</b> access generated report artifacts.",
        ],
    )

    # ---------------------------------------------------------------
    # 4
    # ---------------------------------------------------------------

    page(
        story,
        "4. Company Profile Screen",
        [
            "The Company Profile screen should be the next step after identifying a ticker through screening. It provides a deeper view of the company's financial characteristics.",
        ],
        [
            "Select the required ticker.",
            "Review headline KPI values.",
            "Inspect revenue and net-profit trends.",
            "Review ROE and ROCE.",
            "Inspect Pros & Cons generated by the project's rule-based NLP module.",
            "Use historical trends rather than relying on one year's value.",
            "Investigate missing values instead of interpreting missing data as zero.",
        ],
    )

    # ---------------------------------------------------------------
    # 5
    # ---------------------------------------------------------------

    page(
        story,
        "5. Using the Screener",
        [
            "The screener reduces the Nifty100 universe to a smaller research shortlist using predefined financial and valuation rules.",
        ],
        [
            "<b>Quality Compounder:</b> focuses on quality and growth characteristics.",
            "<b>Value Pick:</b> focuses on valuation and financial quality.",
            "<b>Growth Accelerator:</b> emphasizes growth metrics.",
            "<b>Dividend Champion:</b> emphasizes dividend characteristics.",
            "<b>Debt Free Blue Chip:</b> emphasizes leverage discipline and quality.",
            "<b>Turnaround Watch:</b> focuses on improvement-oriented conditions.",
            "Custom filters can be applied to supported metrics such as ROE, debt-to-equity, free cash flow, revenue CAGR, PAT CAGR, operating margin, P/E, P/B, dividend yield, interest coverage, market cap, net profit, EPS CAGR, asset turnover and sales.",
        ],
    )

    story.append(p("Recommended screening workflow", H2))
    story.append(
        code(
            "1. Run a preset screener\n"
            "2. Review returned companies\n"
            "3. Open Company Profile\n"
            "4. Compare peers\n"
            "5. Review valuation\n"
            "6. Generate a tearsheet"
        )
    )

    # ---------------------------------------------------------------
    # 6
    # ---------------------------------------------------------------

    page(
        story,
        "6. Peer, Sector and Portfolio Analysis",
        [
            "Peer analysis is most useful after screening because it answers a different question: whether a company is strong relative to comparable businesses.",
        ],
        [
            "Review percentile rankings across supported financial metrics.",
            "Compare profitability, growth, leverage, valuation and cash-flow quality together.",
            "Use sector analysis to understand the business context behind a company's metrics.",
            "Avoid comparing financial companies and non-financial companies using identical leverage interpretations without context.",
            "Use the portfolio summary for a compact view of the six principal KPIs.",
            "Portfolio KPIs are Revenue, Net Profit, ROE, ROCE, Debt / Equity and Free Cash Flow.",
        ],
    )

    story.append(p("Trend arrows", H2))
    story.append(
        p(
            "The portfolio report compares the latest available year with the immediately preceding available year. A relative movement within 2% is treated as flat. For Debt / Equity, lower is treated as better."
        )
    )

    # ---------------------------------------------------------------
    # 7
    # ---------------------------------------------------------------

    page(
        story,
        "7. Generating PDF Tearsheets",
        [
            "PDF reports provide static research artifacts for review, sharing and archival. They are generated from existing SQLite data and should not modify source tables.",
        ],
        [
            "Confirm the ticker exists in the database.",
            "Run the appropriate report script.",
            "Read the console output for PASS or DATA ISSUE messages.",
            "Open the generated PDF.",
            "Check the company name, ticker, sector, KPI values and trends.",
            "Check that N/A is used when data is unavailable.",
        ],
    )

    story.append(p("Portfolio Summary", H2))
    story.append(code("python src/reports/portfolio_summary.py"))
    story.append(p("Expected output:", H2))
    story.append(code("reports/portfolio/portfolio_summary.pdf"))
    story.append(
        p(
            "The completed portfolio run contains 92 companies and 92 pages, one page per company in alphabetical ticker order.",
            NOTE,
        )
    )

    # ---------------------------------------------------------------
    # 8
    # ---------------------------------------------------------------

    page(
        story,
        "8. FastAPI Usage",
        [
            "The FastAPI service exposes company and analytical functionality under the /api/v1 prefix.",
        ],
        [
            "Start FastAPI before issuing requests.",
            "Check the HTTP status code before processing a response.",
            "Use the health endpoint as the first diagnostic check.",
            "Inspect the FastAPI terminal for server-side errors.",
        ],
    )

    story.append(p("Health", H2))
    story.append(code("curl http://127.0.0.1:8000/api/v1/health"))

    story.append(p("Companies", H2))
    story.append(code("curl http://127.0.0.1:8000/api/v1/companies"))

    story.append(p("Company", H2))
    story.append(code("curl http://127.0.0.1:8000/api/v1/companies/RELIANCE"))

    story.append(p("Screener", H2))
    story.append(code("curl http://127.0.0.1:8000/api/v1/screener"))

    story.append(p("Interactive API documentation", H2))
    story.append(code("http://127.0.0.1:8000/docs"))

    story.append(PageBreak())

    # ---------------------------------------------------------------
    # 9
    # ---------------------------------------------------------------

    page(
        story,
        "9. ETL and Data Refresh",
        [
            "The dashboard, API and reports depend on the SQLite data foundation. Data refresh should follow a controlled ETL sequence.",
        ],
        [
            "Place source files in the expected input location.",
            "Normalize company identifiers and years.",
            "Load data into SQLite.",
            "Run data-quality checks.",
            "Rebuild downstream KPI outputs when required.",
            "Run the complete test suite.",
            "Regenerate reports after a successful refresh.",
        ],
    )

    story.append(p("Database safety", H2))
    story.append(
        p(
            "Do not manually edit SQLite source tables simply to correct a dashboard or report. Trace the issue to the ETL, normalization or analytics layer responsible for the value.",
            NOTE,
        )
    )

    # ---------------------------------------------------------------
    # 10
    # ---------------------------------------------------------------

    page(
        story,
        "10. Troubleshooting Common Issues",
        [
            "Use the following checks before changing project code.",
        ],
        [
            "<b>Dashboard does not start:</b> verify the virtual environment, Streamlit installation and application path.",
            "<b>API does not start:</b> verify Uvicorn/FastAPI installation and whether port 8000 is occupied.",
            "<b>Database not found:</b> verify data/db/nifty100.db exists and commands are executed from the project root.",
            "<b>Missing PDF values:</b> check whether the underlying table contains the required historical observation.",
            "<b>Incorrect trend:</b> verify the latest and previous years and remember the 2% flat threshold.",
            "<b>API error:</b> call /api/v1/health and inspect the API terminal.",
            "<b>Stale report:</b> regenerate the PDF instead of relying on an older artifact.",
        ],
    )

    # ---------------------------------------------------------------
    # 11
    # ---------------------------------------------------------------

    page(
        story,
        "11. Testing and Code Quality",
        [
            "Testing and linting form the final quality gate before delivery.",
        ],
        [
            "Run Ruff formatting on source and test code.",
            "Run Ruff lint checks.",
            "Run the complete pytest suite.",
            "Run application smoke tests.",
            "Generate representative reports.",
            "Inspect generated PDF artifacts.",
        ],
    )

    story.append(p("Commands", H2))
    story.append(code("ruff format src tests"))
    story.append(code("ruff check src tests"))
    story.append(code("pytest"))

    story.append(
        p(
            "The completed test run reported 211 passed tests. A single dependency deprecation warning was present in the FastAPI/Starlette test-client stack, but it did not fail the test suite.",
            NOTE,
        )
    )

    # ---------------------------------------------------------------
    # 12
    # ---------------------------------------------------------------

    page(
        story,
        "12. Analyst Best Practices and Quick Reference",
        [
            "The application is intended to support structured financial research. It should not be treated as a substitute for analyst judgment.",
        ],
        [
            "Never rely on a single KPI.",
            "Compare latest values with historical context.",
            "Use peer comparisons to identify relative strength.",
            "Investigate unusual ratios before drawing conclusions.",
            "Treat generated Pros & Cons as explainable rule-based signals.",
            "Trace important figures back to the database and calculation logic.",
            "Use PDFs for communication and archival.",
            "Run tests after material code changes.",
        ],
    )

    # ---------------------------------------------------------------
    # 13
    # ---------------------------------------------------------------

    page(
        story,
        "13. Financial KPI Interpretation Guide",
        [
            "The analytics layer calculates a broad set of financial indicators. Analysts should interpret these metrics together rather than treating any individual ratio as a standalone investment signal.",
            "The following guide explains the practical meaning of the major KPIs exposed by the dashboard, screener and reports.",
        ],
        [
            "<b>Revenue Growth / Revenue CAGR:</b> measures the pace at which a company's revenue has expanded over the selected historical period. Higher sustained growth can indicate business expansion, but growth quality should also be checked.",
            "<b>PAT Growth / PAT CAGR:</b> measures the growth of profit after tax. Compare PAT growth with revenue growth to determine whether profitability is keeping pace with sales.",
            "<b>EPS CAGR:</b> measures the compound growth in earnings per share. It can be affected by changes in share count, so it should be interpreted alongside PAT growth.",
            "<b>Net Profit Margin:</b> indicates how much profit is generated from each unit of revenue. A rising margin can indicate improving operating economics, pricing power or cost control.",
            "<b>Operating Profit Margin:</b> measures operating profitability before financing and tax effects. Compare the trend over multiple years rather than relying on one observation.",
            "<b>ROE:</b> measures return generated on shareholder equity. A strong ROE is more meaningful when supported by healthy profitability rather than excessive leverage.",
            "<b>ROCE:</b> measures returns generated on capital employed and is useful for evaluating capital-intensive businesses.",
            "<b>ROA:</b> measures profitability relative to total assets and can help compare asset efficiency across businesses.",
            "<b>Debt-to-Equity:</b> indicates the amount of debt relative to shareholder equity. High leverage can increase financial risk, although appropriate levels vary significantly by sector.",
            "<b>Interest Coverage Ratio:</b> measures the ability to cover interest obligations from operating earnings. Lower values indicate greater pressure on debt servicing.",
            "<b>Free Cash Flow:</b> represents cash available after operating cash generation and capital expenditure. Positive and consistently improving FCF is generally preferable to accounting profit without cash support.",
            "<b>CFO Quality:</b> evaluates the relationship between operating cash flow and reported earnings. It helps identify situations where accounting profits are not strongly supported by cash generation.",
            "<b>P/E:</b> compares market price with earnings. A lower multiple may indicate cheaper valuation, but it does not automatically imply better investment quality.",
            "<b>P/B:</b> compares market value with book value. It can be particularly informative for asset-heavy or financial businesses.",
            "<b>Dividend Yield:</b> measures dividend income relative to market price. Analysts should consider sustainability of dividends rather than yield alone.",
            "<b>Asset Turnover:</b> indicates how efficiently assets are being used to generate revenue.",
        ],
    )

    story.append(p("Quick command reference", H2))

    # ---------------------------------------------------------------
    # 14
    # ---------------------------------------------------------------

    page(
        story,
        "14. Recommended Investment Research Workflow",
        [
            "The application is most effective when analysts follow a consistent research sequence. The workflow below combines screening, fundamental analysis, peer comparison, valuation and reporting.",
        ],
        [
            "<b>Step 1 — Start with the Screener:</b> select a preset strategy or construct a custom screen using financial thresholds.",
            "<b>Step 2 — Review the Shortlist:</b> examine the number of companies returned and identify whether the screen is too restrictive or too broad.",
            "<b>Step 3 — Open Company Profile:</b> investigate revenue, profit, ROE, ROCE and other company-level indicators.",
            "<b>Step 4 — Review Historical Trends:</b> determine whether the current financial position is improving, stable or deteriorating.",
            "<b>Step 5 — Inspect Cash Flow:</b> compare reported earnings with operating cash flow and free cash flow.",
            "<b>Step 6 — Check Leverage:</b> review debt-to-equity and interest coverage while considering the company's sector.",
            "<b>Step 7 — Compare Peers:</b> use percentile rankings to determine whether the company is stronger or weaker than comparable businesses.",
            "<b>Step 8 — Review Valuation:</b> examine P/E, P/B and other available valuation indicators in the context of growth and profitability.",
            "<b>Step 9 — Read Pros & Cons:</b> use the rule-based NLP output to identify potential strengths and weaknesses that deserve further investigation.",
            "<b>Step 10 — Generate the PDF:</b> create a tearsheet when the analysis needs to be archived or shared.",
            "<b>Step 11 — Validate Important Figures:</b> trace unusual or decision-critical values back to the underlying database and calculation module.",
            "<b>Step 12 — Record the Research Conclusion:</b> distinguish between quantitative observations and the analyst's final judgment.",
        ],
    )

    story.append(p("Example research sequence", H2))
    story.append(
        code(
            "Screen → Shortlist → Company Profile → Historical Trends\n"
            "       ↓\n"
            "Cash Flow → Leverage → Peer Comparison → Valuation\n"
            "       ↓\n"
            "Pros & Cons → Analyst Review → PDF Tearsheet"
        )
    )

    story.append(
        p(
            "This workflow prevents valuation or headline metrics from being interpreted without first understanding the company's underlying financial performance.",
            NOTE,
        )
    )

    # ---------------------------------------------------------------
    # 15
    # ---------------------------------------------------------------

    page(
        story,
        "15. Dashboard Screen-by-Screen Analyst Checklist",
        [
            "Use this checklist when reviewing each dashboard screen. It is designed to make the analysis repeatable across different companies and sectors.",
        ],
    )

    story.append(p("Company Profile", H2))
    for item in [
        "Confirm the selected ticker and company name.",
        "Check the sector classification.",
        "Review headline financial KPIs.",
        "Inspect revenue and net-profit trends.",
        "Review ROE and ROCE trends.",
        "Read the generated Pros & Cons.",
        "Investigate unusually high or low ratios.",
    ]:
        story.append(bullet(item))

    story.append(p("Screener", H2))
    for item in [
        "Confirm the selected preset or custom thresholds.",
        "Review the number of companies returned.",
        "Check whether filters are producing an excessively small shortlist.",
        "Open shortlisted companies individually.",
        "Do not treat a screener result as an automatic buy or sell recommendation.",
    ]:
        story.append(bullet(item))

    story.append(p("Peer Analysis", H2))
    for item in [
        "Confirm that the peer group is relevant.",
        "Review percentile rankings.",
        "Compare profitability and growth.",
        "Compare leverage and cash-flow quality.",
        "Investigate companies with unusually strong or weak percentile positions.",
    ]:
        story.append(bullet(item))

    story.append(p("Sector Analysis", H2))
    for item in [
        "Review sector-level averages and distributions.",
        "Identify companies materially different from the sector.",
        "Consider sector-specific business economics when interpreting leverage and margins.",
    ]:
        story.append(bullet(item))

    story.append(p("Portfolio", H2))
    for item in [
        "Review the six principal portfolio KPIs.",
        "Compare latest and previous-year values.",
        "Pay special attention to deteriorating cash flow or rising leverage.",
        "Use the portfolio report for a compact cross-company review.",
    ]:
        story.append(bullet(item))

    story.append(p("Valuation", H2))
    for item in [
        "Review valuation multiples together with growth.",
        "Compare valuation against profitability.",
        "Avoid interpreting a low multiple as automatically undervalued.",
    ]:
        story.append(bullet(item))


    # ---------------------------------------------------------------
        # 16
        # ---------------------------------------------------------------
    
        page(
            story,
            "16. Data Quality, Limitations and Interpretation Rules",
            [
                "The application performs normalization, validation and downstream analytics before data is presented through the dashboard and reports. Analysts should nevertheless understand the limitations of financial datasets.",
                "A calculated metric is only as reliable as the underlying observations and definitions used to calculate it.",
            ],
            [
                "<b>Missing values:</b> N/A indicates that a required observation was unavailable. Do not interpret N/A as zero.",
                "<b>Historical coverage:</b> different companies may have different available historical periods.",
                "<b>Restatements:</b> historical financial statements can change after restatements or reporting adjustments.",
                "<b>Sector differences:</b> leverage, margins, asset turnover and valuation metrics can have very different meanings across industries.",
                "<b>Financial companies:</b> debt-related metrics require additional context for banks, NBFCs and insurance companies.",
                "<b>One-year anomalies:</b> unusual annual results may be caused by exceptional items, acquisitions, impairments or other non-recurring events.",
                "<b>CAGR interpretation:</b> CAGR describes the compound change between endpoints and does not describe the path taken between those endpoints.",
                "<b>Valuation:</b> P/E and P/B are relative indicators and should not be interpreted independently of business quality and growth.",
                "<b>Rule-based NLP:</b> generated Pros & Cons are deterministic analytical signals based on project rules; they are not human investment recommendations.",
                "<b>Screening:</b> a company passing a screener satisfies the configured quantitative conditions but may still require qualitative due diligence.",
                "<b>PDF reports:</b> generated reports represent the data available at the time they were created. Regenerate reports after a material database refresh.",
                "<b>API responses:</b> API consumers should check HTTP status codes and validate response fields before using the results downstream.",
            ],
        )
    
        story.append(p("Recommended validation for an unusual result", H2))
        story.append(
            code(
                "1. Confirm ticker and company name\n"
                "2. Check source financial records\n"
                "3. Check latest available year\n"
                "4. Check previous-year value\n"
                "5. Review KPI calculation logic\n"
                "6. Compare with peer/sector context\n"
                "7. Regenerate report if required"
            )
        )

    commands = [
        ["Task", "Command"],
        ["Start dashboard", "streamlit run src/dashboard/app.py"],
        ["Start API", "uvicorn src.api.main:app --reload --port 8000"],
        ["Run tests", "pytest"],
        ["Format code", "ruff format src tests"],
        ["Lint code", "ruff check src tests"],
        ["Portfolio PDF", "python src/reports/portfolio_summary.py"],
        ["API health", "curl http://127.0.0.1:8000/api/v1/health"],
    ]

    table_rows = [
        [p(f"<b>{row[0]}</b>") if i == 0 else p(row[0]) for i, row in enumerate(row)]
        for row in commands
    ]

    table = Table(table_rows, colWidths=[48 * mm, 112 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B1F3A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#D1D5DB")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(table)

    story.append(Spacer(1, 8 * mm))
    story.append(
        p(
            "<b>Day 44 documentation complete.</b> Use this guide together with README.md, the source modules, dashboard interface, API routes and generated report artifacts.",
            NOTE,
        )
    )


    doc = SimpleDocTemplate(
        str(OUTPUT_PATH),
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Nifty100 Financial Analytics — Analyst Guide",
        author="Nifty100 Financial Analytics",
    )

    doc.build(
        story,
        onFirstPage=footer,
        onLaterPages=footer,
    )


if __name__ == "__main__":
    build_document()
    print(f"Created: {OUTPUT_PATH}")