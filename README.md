# NIFTY 100 Analytics Dashboard

A complete **NIFTY 100 financial analytics platform** built with Python, SQLite, Pandas, Streamlit, and Plotly.

The project ingests and validates financial data, computes financial ratios and growth metrics, provides preset and custom stock screening, performs peer percentile analysis, generates valuation signals, and exposes the results through an interactive **8-screen Streamlit dashboard**.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Data Pipeline](#data-pipeline)
- [Sprint 1 — Data Foundation](#sprint-1--data-foundation)
- [Sprint 2 — Financial Ratio Engine](#sprint-2--financial-ratio-engine)
- [Sprint 3 — Screener and Peer Engine](#sprint-3--screener-and-peer-engine)
- [Sprint 4 — Dashboard and Valuation](#sprint-4--dashboard-and-valuation)
- [Dashboard Screens](#dashboard-screens)
- [Valuation Module](#valuation-module)
- [Database](#database)
- [Outputs and Reports](#outputs-and-reports)
- [Testing and QA](#testing-and-qa)
- [How to Run](#how-to-run)
- [Sprint 4 Retrospective](#sprint-4-retrospective)
- [Definition of Done](#definition-of-done)
- [Future Enhancements](#future-enhancements)

---

## Project Overview

The NIFTY 100 Analytics Dashboard is designed to provide a single interface for analyzing companies across:

- Financial quality
- Profitability
- Growth
- Leverage
- Cash-flow quality
- Capital allocation
- Peer performance
- Valuation
- Historical trends
- Sector-level analysis
- Annual reports

The underlying SQLite database contains data for **92 companies** and supports analysis across available financial years.

---

## Key Features

### Data Foundation
- Excel-to-SQLite data ingestion
- Year and ticker normalization
- 16 data-quality rules
- Primary-key and foreign-key validation
- Duplicate and invalid-record handling
- Load audit reporting

### Financial Analytics
- Net Profit Margin
- Operating Profit Margin
- ROE
- ROCE
- ROA
- Debt-to-Equity
- Interest Coverage
- Asset Turnover
- Free Cash Flow
- CFO Quality
- CapEx Intensity
- FCF Conversion
- Revenue CAGR
- PAT CAGR
- EPS CAGR

### Stock Screener
- 6 preset screeners
- Custom threshold filtering
- 10 dashboard filter controls
- Composite Quality Score
- CSV export
- Financial-sector leverage handling
- Debt-Free handling for Interest Coverage

### Peer Analysis
- 11 peer groups
- 10 percentile-ranked metrics
- D/E inverse percentile ranking
- Peer radar charts
- Peer comparison Excel report

### Valuation
- P/E
- P/B
- EV/EBITDA
- FCF Yield
- Sector median P/E
- Caution / Discount / Fair valuation flags

### Dashboard
- 8 Streamlit screens
- Interactive Plotly charts
- Company search
- Year selection
- Metric filters
- CSV download
- Annual report links
- Capital allocation treemap

---

# Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core programming and analytics |
| Pandas | Data processing and transformation |
| NumPy | Numerical calculations |
| SQLite | Financial analytics database |
| Streamlit | Interactive dashboard |
| Plotly | Interactive charts |
| Matplotlib | Radar/polar charts |
| PyYAML | Screener configuration |
| OpenPyXL | Excel report generation |
| Pytest | Unit testing |

---

# Project Structure

```text
nifty100_project/
│
├── config/
│   └── screener_config.yaml
│
├── data/
│   ├── audit/
│   │   └── load_audit.csv
│   │
│   ├── db/
│   │   └── nifty100.db
│   │
│   ├── processed/
│   │   ├── analysis_cleaned.xlsx
│   │   ├── balancesheet_cleaned.xlsx
│   │   ├── cashflow_cleaned.xlsx
│   │   ├── companies_cleaned.xlsx
│   │   ├── documents_cleaned.xlsx
│   │   ├── financial_ratios_cleaned.xlsx
│   │   ├── market_cap_cleaned.xlsx
│   │   ├── peer_groups_cleaned.xlsx
│   │   ├── profitandloss_cleaned.xlsx
│   │   ├── prosandcons_cleaned.xlsx
│   │   ├── sectors_cleaned.xlsx
│   │   └── stock_prices_cleaned.xlsx
│   │
│   └── raw/
│       ├── analysis.xlsx
│       ├── balancesheet.xlsx
│       ├── cashflow.xlsx
│       ├── companies.xlsx
│       ├── documents.xlsx
│       ├── financial_ratios.xlsx
│       ├── market_cap.xlsx
│       ├── peer_groups.xlsx
│       ├── profitandloss.xlsx
│       ├── prosandcons.xlsx
│       ├── sectors.xlsx
│       └── stock_prices.xlsx
│
├── docs/
│   └── sprint1_retro.md
│
├── notebooks/
│   └── exploratory_queries.sql
│
├── output/
│   ├── capital_allocation.csv
│   ├── peer_comparison.xlsx
│   ├── ratio_edge_cases.log
│   ├── screener_output.xlsx
│   ├── valuation_flags.csv
│   └── valuation_summary.xlsx
│
├── reports/
│   ├── radar_charts/
│   └── validation_failures.csv
│
├── scripts/
│   ├── cleaner.py
│   ├── compute_cagr.py
│   ├── compute_cashflow_kpis.py
│   ├── db_loader.py
│   ├── loader.py
│   ├── normalizer.py
│   ├── populate_financial_ratios.py
│   ├── run_screener.py
│   ├── spot_check.py
│   └── validator.py
│
├── sql/
│   └── schema.sql
│
├── src/
│   ├── analytics/
│   │    ├── clustering.py
│   │    ├── cluster_profiling.py
│   │    ├── cagr.py
│   │    ├── cashflow.py
│   │    ├── composite_preparation.py
│   │    ├── composite_score.py
│   │    ├── peer.py
│   │    ├── peer_comparison.py
│   │    ├── quality_score.py
│   │    ├── radar.py
│   │    ├── ratios.py
│   │    ├── screener_export.py
│   │    ├── screeners.py
│   │    └── valuation.py
│   │
│   ├── api/
│   ├── main.py
│   ├── routers/
│   │   ├── companies.py
│   │   ├── documents.py
│   │   ├── health.py
│   │   ├── peers.py
│   │   ├── portfolio.py
│   │   ├── screener.py
│   │   ├── sectors.py
│   │   └── valuation.py
│   ├── dashboard/
│   │   ├── app.py
│   │   ├── pages/
│   │   │   ├── 01_home.py
│   │   │   ├── 02_profile.py
│   │   │   ├── 03_screener.py
│   │   │   ├── 04_peers.py
│   │   │   ├── 05_trends.py
│   │   │   ├── 06_sectors.py
│   │   │   ├── 07_capital.py
│   │   │   └── 08_reports.py
│   │   │
│   │   └── utils/
│   │       ├── __init__.py
│   │       └── db.py
│   │
│   └── screener/
│       └── engine.py
│
├── tests/
│   ├── test_cagr.py
│   ├── test_cashflow.py
│   ├── test_loader.py
│   ├── test_normalizer.py
│   ├── test_ratios.py
│   └── test_screener_engine.py
│
└── requirements.txt
```

---

# Data Pipeline

The project follows this workflow:

```text
Raw Excel Files
      │
      ▼
Normalization / Cleaning
      │
      ▼
Data Quality Validation
      │
      ▼
SQLite Database
      │
      ├── Financial Ratio Engine
      ├── CAGR Engine
      ├── Cash-Flow KPIs
      ├── Composite Score
      ├── Screener
      ├── Peer Engine
      └── Valuation Engine
              │
              ▼
      Streamlit Dashboard
```

---

# Sprint 1 — Data Foundation

**Days:** 01–07  
**Story Points:** 34 SP  
**Epic:** Data Ingestion & ETL

## Objective

Build a fully loaded and validated SQLite database containing the NIFTY 100 data foundation.

### Completed Work

- Environment setup
- Excel loader
- Year normalization
- Ticker normalization
- 16 data-quality rules
- SQLite schema
- Full data loading
- Load audit
- Manual data review
- Exploratory SQL queries
- ETL unit tests

### Database Foundation

The project maintains a SQLite database:

```text
data/db/nifty100.db
```

Core datasets include:

- Companies
- Profit & Loss
- Balance Sheet
- Cash Flow
- Analysis
- Documents
- Pros and Cons
- Sectors
- Stock Prices
- Financial Ratios
- Peer Groups

### Data Quality

DQ rules cover:

- Primary-key uniqueness
- Company/year uniqueness
- Foreign-key integrity
- Balance-sheet checks
- Operating margin checks
- Sales validation
- Net cash-flow validation
- Tax-rate validation
- Dividend checks
- EPS validation
- URL validation
- BSE balance checks
- Interest coverage checks

The database contains **92 companies**.

---

# Sprint 2 — Financial Ratio Engine

**Days:** 08–14  
**Story Points:** 42 SP  
**Epic:** Financial Ratio Engine

## Objective

Compute 50+ financial KPIs for all companies across available financial years.

### Profitability

- Net Profit Margin
- Operating Profit Margin
- ROE
- ROCE
- ROA

### Leverage and Efficiency

- Debt-to-Equity
- Interest Coverage
- Net Debt
- Asset Turnover

### Growth

- Revenue CAGR — 3yr / 5yr / 10yr
- PAT CAGR — 3yr / 5yr / 10yr
- EPS CAGR — 3yr / 5yr / 10yr

### Cash Flow

- Free Cash Flow
- CFO Quality Score
- CapEx Intensity
- FCF Conversion Rate

### Edge Cases

The ratio engine handles:

- Zero denominators
- Negative equity
- Debt-free companies
- Negative CAGR bases
- Turnaround cases
- Decline-to-loss cases
- Insufficient historical data
- Financial-sector leverage
- ROE/ROCE source-value anomalies

---

# Sprint 3 — Screener and Peer Engine

**Days:** 15–21  
**Story Points:** 49 SP  
**Epics:** Screener + Peer Engine

## Screener

Six preset screeners are implemented:

1. **Quality Compounder**
2. **Value Pick**
3. **Growth Accelerator**
4. **Dividend Champion**
5. **Debt-Free Blue Chip**
6. **Turnaround Watch**

The screener also supports custom threshold filtering.

### Composite Quality Score

The composite score uses four major categories:

| Category | Weight |
|---|---:|
| Profitability | 35% |
| Cash Quality | 30% |
| Growth | 20% |
| Leverage | 15% |

Metrics are normalized using P10/P90 winsorization and scaled to a 0–100 range.

Sector-relative scoring is also supported.

## Peer Analysis

The project contains **11 peer groups**:

- Automobiles
- Consumer Finance
- FMCG
- IT Services
- Life Insurance
- Oil & Gas
- Pharmaceuticals
- Power & Utilities
- Private Banks
- Public Sector Banks
- Steel

The peer engine calculates percentile ranks for:

- ROE
- ROCE
- Net Profit Margin
- D/E
- FCF
- PAT CAGR 5yr
- Revenue CAGR 5yr
- EPS CAGR 5yr
- Interest Coverage
- Asset Turnover

For D/E, the percentile is inverted so that **lower leverage receives a better rank**.

---

# Sprint 4 — Dashboard and Valuation

**Days:** 22–28  
**Story Points:** 55 SP  
**Epics:** Streamlit Dashboard + Valuation

## Objective

Deliver a fully working 8-screen Streamlit dashboard and valuation module.

The dashboard supports the available **92-company universe**.

---

# Dashboard Screens

## 1. Home — `01_home.py`

Provides a high-level NIFTY 100 overview.

### Features

- Average ROE
- Median P/E
- Median D/E
- Total Companies
- Median Revenue CAGR 5yr
- Debt-Free Companies
- Sector breakdown donut chart
- Top 5 companies by Composite Quality Score
- Year selector

---

## 2. Company Profile — `02_profile.py`

Provides detailed company-level analysis.

### Features

- Company/ticker search
- Autocomplete selection
- Company name
- Sector
- Sub-sector
- NSE ticker
- Company description
- ROE
- ROCE
- Net Profit Margin
- D/E
- Revenue CAGR 5yr
- FCF
- 10-year Revenue and Net Profit chart
- ROE/ROCE historical chart
- Pros and Cons

If a ticker is unavailable, the screen displays a friendly message rather than crashing.

---

## 3. Stock Screener — `03_screener.py`

Filters companies using financial quality, growth, valuation, and leverage metrics.

### Filters

- ROE minimum
- D/E maximum
- FCF minimum
- Revenue CAGR minimum
- PAT CAGR minimum
- OPM minimum
- P/E maximum
- P/B maximum
- Dividend Yield minimum
- Interest Coverage minimum

### Presets

- Quality Compounder
- Value Pick
- Growth Accelerator
- Dividend Champion
- Debt-Free Blue Chip
- Turnaround Watch

### Other Features

- Live result count
- Results table
- Composite score
- CSV download
- Extreme slider handling
- Missing-value handling

---

## 4. Peer Comparison — `04_peers.py`

Compares companies against their peer group.

### Features

- Peer-group dropdown
- 11 peer groups
- Radar chart
- Company vs peer average
- 8 comparison metrics
- Side-by-side peer KPI table
- Benchmark company highlighting

---

## 5. Trend Analysis — `05_trends.py`

Provides historical trend analysis for an individual company.

### Features

- Company search
- Multi-metric selector
- Up to 3 metrics overlaid
- 10-year line chart
- YoY percentage change annotations
- Partial-history handling

---

## 6. Sector Analysis — `06_sectors.py`

Provides sector-level comparison.

### Bubble Chart

- X-axis = Revenue
- Y-axis = ROE
- Bubble size = Market Cap
- Colour = Sub-sector

### Additional Analysis

A sector median KPI bar chart is displayed below the bubble chart.

---

## 7. Capital Allocation Map — `07_capital.py`

Visualizes company capital allocation patterns.

### Features

- Plotly treemap
- All 92 companies
- 8 capital allocation patterns
- Companies grouped by pattern
- Interactive pattern selection
- Company list for selected pattern

The eight patterns are based on the signs of:

- CFO
- CFI
- CFF

Examples include:

- Reinvestor
- Shareholder Returns
- Liquidating Assets
- Distress Signal
- Growth Funded by Debt
- Cash Accumulator
- Pre-Revenue
- Mixed

---

## 8. Annual Reports — `08_reports.py`

Provides annual-report access for selected companies.

### Features

- Company search
- Available report years
- Clickable BSE PDF links
- Missing/404 report handling
- Red **Report unavailable** badge when a report cannot be accessed

---

# Valuation Module

Implementation:

```text
src/analytics/valuation.py
```

## FCF Yield

FCF Yield is calculated as:

```text
FCF Yield (%) =
FCF / Market Capitalization × 100
```

## Sector Median P/E

For each broad sector, the latest available P/E values are used to calculate the sector median.

## Valuation Flags

| Condition | Flag |
|---|---|
| P/E > Sector Median × 1.5 | Caution |
| P/E < Sector Median × 0.7 | Discount |
| Otherwise | Fair |

## Generated Files

```text
output/valuation_summary.xlsx
output/valuation_flags.csv
```

The valuation summary contains:

- company_id
- company_name
- sector
- P/E
- P/B
- EV/EBITDA
- FCF_yield_pct
- 5yr_median_PE
- PE_vs_sector_median_pct
- flag

The completed valuation run contains **92 companies**.

---

# Database

SQLite database:

```text
data/db/nifty100.db
```

Current database tables include:

```text
analysis
balancesheet
cashflow
cashflow_kpis
companies
documents
financial_ratios
growth_metrics
market_cap
peer_percentiles
profitandloss
prosandcons
sectors
stock_prices
```

The dashboard accesses database information through:

```text
src/dashboard/utils/db.py
```

Database query functions use Streamlit caching to reduce repeated database work.

---

# Outputs and Reports

Important generated outputs:

| File | Purpose |
|---|---|
| `output/capital_allocation.csv` | Capital allocation pattern classification |
| `output/screener_output.xlsx` | Six preset screener outputs |
| `output/peer_comparison.xlsx` | Peer-group comparison report |
| `output/valuation_summary.xlsx` | Full valuation analysis |
| `output/valuation_flags.csv` | Caution and Discount companies |
| `output/ratio_edge_cases.log` | Ratio calculation anomalies |
| `reports/validation_failures.csv` | Data-quality validation results |
| `output/load_audit.csv` | Data-loading audit |

Radar charts are stored in:

```text
reports/radar_charts/
```

---

# Testing and QA

The project includes tests for:

- CAGR calculations
- Cash-flow KPIs
- Data loading
- Normalization
- Financial ratios
- Screener engine

Run the complete test suite with:

```bash
pytest
```

## Sprint 4 QA

The dashboard was tested for:

- All 8 screens
- Multiple companies across sectors
- Partial historical datasets
- Extreme screener slider values
- Missing/NaN metric values
- Chart sizing
- Company profile loading
- CSV download
- Peer comparison
- Sector analysis
- Capital allocation
- Annual reports
- Valuation outputs

Partial-data companies identified during QA included:

| Company | Available Years |
|---|---:|
| JIOFIN | 2 |
| LICI | 6 |
| ATGL | 7 |
| ADANIGREEN | 8 |
| HAL | 9 |

These cases were verified to work without dashboard crashes.

---

# Sprint 5 — Intelligence, NLP & PDF Reports

**Days:** 29–35  
**Epic:** Cash-Flow Intelligence + NLP + PDF Reporting

## Objective

Extend the financial analytics platform with explainable cash-flow intelligence,
rule-based NLP analysis, annual-report text parsing, and automated PDF reporting.

## Cash-Flow Intelligence

The project calculates additional cash-flow quality and capital-allocation
metrics from the underlying financial statements.

### Implemented KPIs

- Free Cash Flow
- CFO Quality Score
- CapEx Intensity
- FCF Conversion Rate
- Cash-flow trend analysis
- Cash-flow quality classification

The cash-flow intelligence pipeline handles missing values, insufficient
historical periods and unusual financial conditions without causing the
downstream analytics pipeline to fail.

## NLP Pros & Cons Generator

A rule-based financial NLP module generates explainable company-level
strengths and weaknesses.

### Features

- 12 financial Pro rules
- 12 financial Con rules
- Confidence scoring from 0–100
- Confidence threshold above 60
- Historical consecutive-year validation
- Company coverage validation
- Explainable rule-based output

Generated output:

text
output/pros_cons_generated.csv
---

# Sprint 6 — Advanced Analytics & API

**Days:** 36–43  
**Epic:** Advanced Financial Analytics + FastAPI Integration

## Objective

Extend the NIFTY100 analytics platform with financial clustering, cluster
profiling, outlier detection, portfolio statistics, and a production-style
FastAPI service layer.

## KMeans Financial Clustering

The project groups companies into **5 financial archetypes** using KMeans
clustering.

### Clustering Features

The clustering model uses:

- Return on Equity
- Debt-to-Equity
- Revenue CAGR 5yr
- FCF CAGR 5yr
- Operating Profit Margin

### Processing Pipeline

```text
Company KPI Data
      ↓
Sector-Median Missing-Value Imputation
      ↓
Feature Standardization
      ↓
KMeans Clustering
      ↓
5 Financial Clusters
      ↓
Cluster Labels
      ↓
Cluster Profiling

# How to Run

## 1. Clone or open the project

Open the project directory:

```bash
cd nifty100_project
```

## 2. Create and activate the virtual environment

### Windows PowerShell

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

## 3. Install dependencies

```bash
pip install -r requirements.txt
```

## 4. Run the Streamlit dashboard

```bash
streamlit run src/dashboard/app.py
```

The dashboard runs locally and is intended to open at:

```text
http://localhost:8501
```

## 5. Run tests

```bash
pytest
```

## 6. Run valuation analysis

```bash
python src/analytics/valuation.py
```

Expected valuation output:

```text
output/valuation_summary.xlsx
output/valuation_flags.csv
```

---

# Useful Commands

### Start Dashboard

```bash
streamlit run src/dashboard/app.py
```

### Run Tests

```bash
pytest
```

### Run Valuation

```bash
python src/analytics/valuation.py
```

### Open Python Database Check

```bash
python
```

Example:

```python
import sqlite3
import pandas as pd

conn = sqlite3.connect("data/db/nifty100.db")

df = pd.read_sql_query(
    "SELECT * FROM companies",
    conn
)

print(df.head())

conn.close()
```

---

# Sprint 4 Retrospective

## UX Decisions

- Dashboard screens are separated into focused analytical views.
- Company search is used where company-level exploration is required.
- Sidebar controls are used for filtering and year selection.
- Plotly charts are used for interactive exploration.
- Result counts are displayed above screener results.
- CSV export is provided directly from the screener.
- Missing values are displayed as `N/A` instead of causing application errors.
- Partial historical data is shown using the data that is available rather than blocking the screen.

## Data Edge Cases

During QA, several companies were identified with fewer than 10 years of financial data.

The verified partial-data cases were:

- JIOFIN — 2 years
- LICI — 6 years
- ATGL — 7 years
- ADANIGREEN — 8 years
- HAL — 9 years

These cases were tested to confirm that the dashboard remains functional.

The database also contains some company-year records with multiple rows in certain source-derived tables. These records were investigated during development rather than being assumed to be simple duplicates, because some records with the same company ID and year contain different business data.

## Performance

The Company Profile screen was tested as part of Sprint 4 integration QA, with the requirement that company profile loading remain below the 3-second target.

Database queries are cached through Streamlit's `st.cache_data` mechanism to reduce repeated query execution.

## QA Result

The Sprint 4 dashboard screens and major interaction paths were verified as working, including:

- Home
- Company Profile
- Screener
- Peer Comparison
- Trend Analysis
- Sector Analysis
- Capital Allocation
- Annual Reports

---

# Definition of Done

## Sprint 1

- [x] SQLite database created
- [x] 92 companies loaded
- [x] Data quality validation implemented
- [x] ETL tests completed
- [x] Load audit generated

## Sprint 2

- [x] Financial ratio engine implemented
- [x] CAGR engine implemented
- [x] Cash-flow KPIs implemented
- [x] Financial-sector leverage handling implemented
- [x] Edge cases documented
- [x] KPI tests completed

## Sprint 3

- [x] Screener engine implemented
- [x] Six preset screeners implemented
- [x] Composite Quality Score implemented
- [x] Peer percentile engine implemented
- [x] Eleven peer groups populated
- [x] Radar charts generated
- [x] Peer comparison Excel generated

## Sprint 4

- [x] Streamlit application created
- [x] Eight dashboard screens implemented
- [x] Screener CSV export implemented
- [x] Trend analysis implemented
- [x] Sector analysis implemented
- [x] Capital allocation map implemented
- [x] Annual reports screen implemented
- [x] Valuation module implemented
- [x] Valuation Excel generated
- [x] Valuation CSV generated
- [x] Integration QA completed
- [x] Partial-data cases verified
- [x] Missing-data handling verified
- [x] Dashboard screens verified

---

# Project Status

**Status: Sprint 6 — Day 44 Completed**

The NIFTY 100 Financial Analytics platform has progressed from a data-foundation
pipeline into a complete financial analytics and research application.

## Completed Capabilities

### Data Engineering
- Excel-to-SQLite ETL pipeline
- Data normalization and cleaning
- 16 data-quality rules
- Duplicate and invalid-record handling
- Load audit
- SQLite database with 92 companies

### Financial Analytics
- 50+ financial KPIs
- Profitability ratios
- Leverage metrics
- Growth CAGR metrics
- Cash-flow KPIs
- Composite Quality Score
- Valuation analytics

### Intelligence
- Rule-based NLP Pros & Cons generation
- Cash-flow intelligence
- Capital allocation classification
- KMeans financial clustering
- Cluster profiling
- Financial correlation analysis
- Sector-level outlier detection
- Portfolio statistics

### Screening and Peer Analysis
- 6 preset screeners
- Custom screening thresholds
- Composite scoring
- 11 peer groups
- Peer percentile rankings
- Peer comparison reports
- Radar charts

### Dashboard
- 8-screen Streamlit dashboard
- Company profiles
- Stock screening
- Peer comparison
- Trend analysis
- Sector analysis
- Capital allocation
- Annual reports
- Valuation analysis

### Reporting
- Company PDF tearsheets
- Portfolio PDF summary
- Excel analytical reports
- CSV analytical outputs
- Analyst documentation

### API
- FastAPI application
- REST endpoints under `/api/v1`
- Company endpoints
- Screener endpoint
- Sector endpoints
- Peer endpoints
- Portfolio endpoints
- Valuation endpoints
- Document endpoints
- Health endpoint
- CORS middleware
- Request logging middleware

### Quality Assurance
- 211 automated tests passing
- Ruff formatting completed
- Ruff linting completed
- Concurrent API load testing completed
- Streamlit/FastAPI integration testing completed
- Company Profile performance testing completed
- Partial-data scenarios validated

# Performance & Integration Testing

The project underwent dedicated performance and integration testing during
Sprint 6 to verify that the API and dashboard operate reliably under expected
development workloads.

## Screener API Concurrent Load Test

The screener API was tested with **10 concurrent requests** using Python
threading.

| Metric | Result |
|---|---:|
| Concurrent requests | 10 |
| Total elapsed time | 0.274 sec |
| Average request time | 0.177 sec |
| Slowest request | 0.237 sec |
| HTTP 200 responses | 10 / 10 |
| Acceptance target | < 10 sec |
| Result | **PASS** |

All 10 concurrent API requests completed successfully with HTTP 200 responses.

The measured total execution time of 0.274 seconds was significantly below the
10-second acceptance target.

## Streamlit + FastAPI Integration

The complete application was also tested with both services running
simultaneously:

text
Streamlit Dashboard → http://localhost:8501
FastAPI Service     → http://127.0.0.1:8000


Then add:

```markdown
# Testing Status

The project uses automated unit, integration and quality checks across the
ETL, data-quality, KPI, screener and API layers.

## Automated Test Suite

The complete test suite was executed successfully:

```text
211 passed
## Documentation

The project includes a dedicated analyst guide:

text
docs/analyst_guide.pdf
---

### Final Future Enhancements

I would change your Future Enhancements to:

```markdown
# Future Enhancements

Potential future improvements include:

- Automated daily market-data refresh
- User authentication and role-based access
- Portfolio tracking
- User watchlists
- DCF valuation model
- Historical valuation charts
- Automated report scheduling
- Additional technical indicators
- Cloud deployment
- Scheduled ETL execution
- Dashboard performance monitoring
- API authentication and rate limiting
- API pagination and advanced query parameters

## Author / Project

**NIFTY 100 Analytics Project**

Built as a structured financial-data engineering and analytics project covering:

**ETL → Data Quality → Financial Analytics → Screening → Peer Analysis → Valuation → Interactive Dashboard**
