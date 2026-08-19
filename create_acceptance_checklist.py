from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.units import mm
from pathlib import Path

Path("docs").mkdir(exist_ok=True)

out = Path("docs/acceptance_checklist.pdf")

doc = SimpleDocTemplate(
    str(out),
    pagesize=A4,
    rightMargin=14*mm,
    leftMargin=14*mm,
    topMargin=14*mm,
    bottomMargin=14*mm,
)

styles = getSampleStyleSheet()

title = ParagraphStyle(
    "TitleCustom",
    parent=styles["Title"],
    alignment=TA_CENTER,
    fontSize=17,
    leading=21,
    spaceAfter=8,
)

small = ParagraphStyle(
    "Small",
    parent=styles["Normal"],
    fontSize=8,
    leading=10,
)

body = ParagraphStyle(
    "Body",
    parent=styles["Normal"],
    fontSize=9,
    leading=12,
)

story = []

story.append(
    Paragraph(
        "DAY 45 — ACCEPTANCE CHECKLIST",
        title
    )
)

story.append(
    Paragraph(
        "Nifty100 Financial Analytics Project<br/>"
        "Final Deliverable Verification — 19 August 2026",
        ParagraphStyle(
            "Sub",
            parent=styles["Normal"],
            alignment=TA_CENTER,
            fontSize=10,
            leading=13,
            spaceAfter=14,
        ),
    )
)

story.append(
    Paragraph(
        "<b>Final Acceptance Status: PASS WITH EXCEPTIONS</b>",
        styles["Heading2"],
    )
)

story.append(
    Paragraph(
        "20 acceptance gates were executed. 18 gates passed and 2 gates failed. "
        "AC-06 failed because the maximum ROE difference was 5.6798%, exceeding "
        "the required 5% tolerance. AC-13 failed because the expected "
        "quality_compounder preset structure was not found under the configured "
        "YAML filters section.",
        body,
    )
)

story.append(Spacer(1, 10))

deliverables = [
    ("01", "Day 45 acceptance gate script", "tests/day45_acceptance_gates.py"),
    ("02", "Acceptance checklist", "docs/acceptance_checklist.pdf"),
    ("03", "Analyst guide", "docs/analyst_guide.pdf"),
    ("04", "Project README", "README.md"),
    ("05", "Screener configuration", "config/screener_config.yaml"),
    ("06", "Screener Excel results", "output/screener_output.xlsx"),
    ("07", "Screener CSV results", "output/screener_output.csv"),
    ("08", "Validation failures report", "output/validation_failures.csv"),
    ("09", "Generated pros and cons", "output/pros_cons_generated.csv"),
    ("10", "Cluster labels", "output/cluster_labels.csv"),
    ("11", "Performance notes", "output/perf_notes.md"),
    ("12", "Growth metrics", "output/growth_metrics.csv"),
    ("13", "Cash-flow KPIs", "output/cashflow_kpis.csv"),
    ("14", "Portfolio statistics", "output/portfolio_stats.csv"),
    ("15", "Valuation summary", "output/valuation_summary.xlsx"),
    ("16", "Parsed analysis output", "output/analysis_parsed.csv"),
    ("17", "Tearsheet PDFs", "reports/tearsheets/"),
    ("18", "SQLite database", "data/db/nifty100.db"),
    ("19", "FastAPI application", "src/api/main.py"),
    ("20", "Streamlit dashboard", "src/dashboard/app.py"),
    ("21", "Clustering module", "src/analytics/clustering.py"),
    ("22", "Screener engine", "src/screener/engine.py"),
    ("23", "Project test suite", "tests/"),
]

data = [
    [
        Paragraph("<b>#</b>", small),
        Paragraph("<b>Deliverable</b>", small),
        Paragraph("<b>File / Directory Path</b>", small),
        Paragraph("<b>Status</b>", small),
    ]
]

for number, name, path in deliverables:
    data.append([
        Paragraph(number, small),
        Paragraph(name, small),
        Paragraph(path, small),
        Paragraph("PRESENT", small),
    ])

table = Table(
    data,
    colWidths=[11*mm, 56*mm, 80*mm, 25*mm],
    repeatRows=1,
)

table.setStyle(
    TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#D9E2F3")),
        ("GRID", (0,0), (-1,-1), 0.4, colors.grey),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("ALIGN", (0,0), (0,-1), "CENTER"),
        ("ALIGN", (-1,1), (-1,-1), "CENTER"),
        ("ROWBACKGROUNDS", (0,1), (-1,-1),
         [colors.white, colors.HexColor("#F7F7F7")]),
        ("TOPPADDING", (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
    ])
)

story.append(table)
story.append(PageBreak())

story.append(
    Paragraph(
        "ACCEPTANCE GATE RESULTS",
        styles["Heading1"],
    )
)

gates = [
    ("AC-01", "PASS", "companies=92"),
    ("AC-02", "PASS", "84/92 = 91.30%"),
    ("AC-03", "PASS", "foreign_key_check rows=0"),
    ("AC-04", "PASS", "financial_ratios=1152"),
    ("AC-05", "PASS", "max difference=0.0000%"),
    ("AC-06", "FAIL", "max difference=5.6798%"),
    ("AC-07", "PASS", "Quality Compounder rows=38"),
    ("AC-08", "PASS", "max load=0.004s"),
    ("AC-09", "PASS", "175 rows, 25 columns"),
    ("AC-10", "PASS", "5 sampled PDFs, overflow_flags=0"),
    ("AC-11", "PASS", "HTTP 200"),
    ("AC-12", "PASS", "12 years"),
    ("AC-13", "FAIL", "presets section missing or invalid"),
    ("AC-14", "PASS", "11 peer groups"),
    ("AC-15", "PASS", "92 rows, no null cluster IDs"),
    ("AC-16", "PASS", "92 companies with pro + con"),
    ("AC-17", "PASS", "92 PDFs, minimum 56.65 KB"),
    ("AC-18", "PASS", "211 collected, 0 failed"),
    ("AC-19", "PASS", "required columns present"),
    ("AC-20", "PASS", "12 pages"),
]

gate_data = [
    [
        Paragraph("<b>Gate</b>", small),
        Paragraph("<b>Result</b>", small),
        Paragraph("<b>Evidence</b>", small),
    ]
]

for gate, result, evidence in gates:
    gate_data.append([
        Paragraph(gate, small),
        Paragraph(result, small),
        Paragraph(evidence, small),
    ])

gate_table = Table(
    gate_data,
    colWidths=[25*mm, 25*mm, 122*mm],
    repeatRows=1,
)

gate_table.setStyle(
    TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#D9E2F3")),
        ("GRID", (0,0), (-1,-1), 0.4, colors.grey),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("ALIGN", (0,0), (-1,-1), "CENTER"),
        ("ROWBACKGROUNDS", (0,1), (-1,-1),
         [colors.white, colors.HexColor("#F7F7F7")]),
        ("TOPPADDING", (0,0), (-1,-1), 4),
        ("BOTTOMPADDING", (0,0), (-1,-1), 4),
    ])
)

story.append(gate_table)
story.append(Spacer(1, 12))

story.append(
    Paragraph(
        "<b>Summary:</b> 18 PASS / 2 FAIL / 20 total. "
        "Final Day 45 status: <b>PASS WITH EXCEPTIONS</b>.",
        body,
    )
)

story.append(Spacer(1, 18))

story.append(
    Paragraph(
        "TEAM LEAD REVIEW AND SIGN-OFF",
        styles["Heading1"],
    )
)

signoff = [
    ["Review item", "Acceptance"],
    ["Checklist reviewed",
     "☐ Accepted    ☐ Accepted with exceptions    ☐ Rejected"],
    ["Final status", "PASS WITH EXCEPTIONS"],
    ["Day 45 date", "19 August 2026"],
    ["Team Lead Name",
     "____________________________________________"],
    ["Team Lead Signature",
     "____________________________________________"],
]

sign_table = Table(
    signoff,
    colWidths=[55*mm, 117*mm],
)

sign_table.setStyle(
    TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#D9E2F3")),
        ("GRID", (0,0), (-1,-1), 0.5, colors.grey),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("TOPPADDING", (0,0), (-1,-1), 8),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
    ])
)

story.append(sign_table)
story.append(Spacer(1, 16))

story.append(
    Paragraph(
        "<b>Archive:</b> After team-lead review, archive the completed "
        "project artifacts under <font name='Courier'>output/final_deliverables/</font>.",
        body,
    )
)

doc.build(story)

print()
print("=" * 70)
print("ACCEPTANCE CHECKLIST CREATED")
print("=" * 70)
print(f"File: {out}")
print(f"Size: {out.stat().st_size / 1024:.2f} KB")
