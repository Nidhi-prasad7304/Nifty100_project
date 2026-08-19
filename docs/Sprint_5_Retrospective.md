SPRINT 5 RETROSPECTIVE

Sprint Overview

Sprint: Sprint 5
Project: Nifty100 Financial Analytics
Focus: Cashflow Intelligence, NLP Pros/Cons, PDF Reporting, Portfolio Summary and Final Reporting

1. Sprint Goal

The goal of Sprint 5 was to complete the reporting and financial-intelligence layer of the Nifty100 Financial Analytics project.

The sprint focused on:

Cashflow Intelligence

Automated Pros/Cons generation

Company financial tearsheets

Sector-level PDF reports

Portfolio Summary PDF

Final report validation

Sprint review and team-lead demonstration

2. What Was Completed

Day 33 — Company Tearsheet Validation

A five-company validation was performed before batch report generation.

Validated companies:

TCS

HDFCBANK

RELIANCE

SUNPHARMA

TATASTEEL

Result

5 / 5 companies passed

The validation confirmed that the tearsheet generation process was working correctly for representative companies.

3. Day 34 — Batch Company Tearsheet Generation

The batch generator processed the complete company universe.

Final Result

Metric

Result

Companies in universe

92

Successfully generated

91

Generation failures

0

Skipped

1

PDF files generated

91

Expected PDF files

91

Count validation

PASS

Skipped Company

JIOFIN was skipped because it had only 2 usable P&L years, while the report requires at least 3 usable years.

This was an intentional validation rule and not a generation failure.

Output

output/reports/tearsheets/

4. Day 34 — Sector Report Generation

Sector-level reports were generated using the sector information available in the financial analytics data.

Final Result

Metric

Result

Expected sectors

11

Generated PDFs

11

Generation status

PASS

The sector reports contain:

Sector summary

Median financial KPIs

Company comparison

Revenue

Net Profit

ROE

ROCE

Debt / Equity

Free Cash Flow

Operating Margin

Output

output/reports/sector/

5. Day 35 — Portfolio Summary

The Portfolio Summary PDF was generated successfully.

Final Result

Metric

Result

Companies in universe

92

Portfolio pages

92

Generation failures

0

Status

PASS

Each company receives one page containing:

Company name

Ticker

Sector

Top 6 KPIs

Year-over-year trend indicators

Up arrow for improvement

Down arrow for decline

Right arrow when movement is within 2%

Output

reports/portfolio/portfolio_summary.pdf

6. What Went Well

6.1 Reporting Pipeline Worked End-to-End

The reporting layer successfully connected the existing database and analytics outputs to PDF reports.

The final pipeline produced:

Company tearsheets

Sector reports

Portfolio Summary

without generation failures.

6.2 Validation Was Built Into the Process

The reporting process included explicit validation rather than relying only on successful script execution.

Examples:

Five-company tearsheet validation

Batch PDF count validation

Sector PDF count validation

Portfolio page-count validation

Minimum P&L-year eligibility rule

6.3 Existing Analytics Were Reused

The reporting layer reused existing project outputs rather than modifying the source financial tables.

This helped keep the reporting process separated from the underlying data foundation.

6.4 Missing Data Was Handled

The report generator was designed to handle unavailable metrics and charts without causing the entire report generation process to fail.

6.5 Final Portfolio Coverage Was Complete

Although JIOFIN was intentionally excluded from company tearsheet generation because of insufficient P&L history, the Portfolio Summary successfully generated pages for all 92 companies.

7. Challenges Encountered

7.1 year_num Error During Batch Generation

The first Day 34 batch execution failed for all companies with:

'year_num'

The issue was caused by report logic expecting a normalized numeric year before it was available.

Resolution

The reporting code was updated to normalize the year column before using year_num.

After the fix:

91 PASS
0 FAIL
1 SKIP

7.2 Sector Column Location

The companies table did not contain a broad_sector or sector column.

The actual database structure showed that sector information was available in:

financial_ratios.broad_sector

The sector-reporting logic was therefore aligned with the actual database schema.

After the correction:

11 / 11 sector reports generated

7.3 Insufficient Historical Data

JIOFIN had only two usable P&L years.

The Day 34 requirement was to skip companies with fewer than three usable P&L years.

Therefore JIOFIN was correctly recorded in:

output/skipped_tearsheets.csv

This demonstrates that the skip was a controlled business rule rather than an unexpected failure.

8. What Could Be Improved

8.1 Schema Discovery Earlier

The initial report implementation assumed that sector information existed in the companies table.

A better approach would be to inspect the database schema before implementing report-specific queries.

Improvement

Create a reusable schema-mapping layer that identifies:

Company name

Sector

Year

Revenue

Profit

Ratio fields

Cash-flow fields

before report generation starts.

8.2 More Automated Preflight Checks

The initial year_num issue could have been caught before running the complete 92-company batch.

Improvement

Add a Day 34 preflight validation that checks:

Required tables exist

Required columns exist

Year normalization works

Company count is valid

Sector information is available

Required report output directories are writable

8.3 Report Visual QA

The current validation primarily confirms successful PDF generation and counts.

Improvement

Add visual QA checks for:

Page count

Blank pages

Chart presence

Text overflow

Table overflow

Missing KPI values

Header/footer consistency

8.4 More Representative Demo Coverage

The final demonstration should include companies from different sectors so that the team lead can see how the reporting behaves across different business models.

9. Sprint Metrics

Area

Final Result

Day 33 validation

5 / 5 PASS

Company tearsheets

91 generated

Company generation failures

0

Companies skipped by rule

1

Sector reports

11 generated

Sector generation failures

0

Portfolio pages

92

Portfolio generation failures

0

10. Sprint Review / Team Lead Demo

The Sprint 5 demo should demonstrate the following deliverables.

10.1 Three Tearsheet PDFs

Recommended examples:

output/reports/tearsheets/TCS_tearsheet.pdf
output/reports/tearsheets/HDFCBANK_tearsheet.pdf
output/reports/tearsheets/RELIANCE_tearsheet.pdf

These companies were also part of the Day 33 validation.

The demo should highlight:

KPI tiles

Revenue and Net Profit trends

ROE / ROCE trends

Balance Sheet composition

Cash Flow waterfall

Pros

Cons

Capital Allocation

10.2 Cashflow Intelligence

Demonstrate:

output/cashflow_intelligence.xlsx

Explain how the cash-flow intelligence output supports analysis of company cash generation and quality.

10.3 Automated Pros/Cons

Demonstrate:

output/pros_cons_generated.csv

Explain that the generated pros and cons are used as inputs for company-level reporting.

10.4 Portfolio Summary

Demonstrate:

reports/portfolio/portfolio_summary.pdf

Highlight that the report contains:

92 companies → 92 pages

with company-level KPIs and trend indicators.

11. Sprint 5 Final Assessment

Completed Successfully

Company tearsheet validation

Batch company tearsheets

Sector PDF reports

Portfolio Summary PDF

Report count validation

Minimum-history skip rule

Cashflow Intelligence deliverable

Automated Pros/Cons deliverable

Team-lead demo preparation

Overall Sprint Status

SPRINT 5 — COMPLETE

The sprint successfully delivered the reporting and intelligence outputs required for the Nifty100 Financial Analytics project.

12. Key Takeaway

Sprint 5 transformed the underlying financial analytics into presentation-ready outputs.

The final reporting layer provides:

Financial Database
       ↓
Financial Analytics
       ↓
Cashflow Intelligence
       ↓
Pros / Cons Generation
       ↓
Company Tearsheets
       ↓
Sector Reports
       ↓
Portfolio Summary

This completes the major reporting objectives of Sprint 5.