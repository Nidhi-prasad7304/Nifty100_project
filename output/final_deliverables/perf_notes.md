# Day 43 — Performance & Integration Testing

## Test Date

2026-08-18

## 1. Screener API Concurrent Load Test

### Requirement

Run 10 concurrent Screener API calls using Python threading and verify that all requests complete within 10 seconds.

### Endpoint

`http://127.0.0.1:8000/api/v1/screener`

### Results

| Metric | Result |
|---|---:|
| Concurrent requests | 10 |
| Successful requests | 10/10 |
| Failed requests | 0/10 |
| Total elapsed time | 0.274 sec |
| Average request time | 0.177 sec |
| Slowest request | 0.237 sec |
| HTTP status | 200 for all requests |
| Requirement | All 10 within 10 sec |
| Result | PASS |

### Individual Request Times

| Call | Response Time | Status |
|---|---:|---|
| 01 | 0.099 sec | PASS |
| 02 | 0.190 sec | PASS |
| 03 | 0.189 sec | PASS |
| 04 | 0.237 sec | PASS |
| 05 | 0.195 sec | PASS |
| 06 | 0.186 sec | PASS |
| 07 | 0.184 sec | PASS |
| 08 | 0.167 sec | PASS |
| 09 | 0.167 sec | PASS |
| 10 | 0.157 sec | PASS |

**Conclusion:** The Screener API successfully handled all 10 concurrent requests well within the 10-second target.

---

## 2. Dashboard Performance — Company Profile

### Requirement

Measure the Company Profile screen/data load for 5 tickers. Each load must complete within 3 seconds.

### Test Method

The Streamlit Company Profile page was executed using Streamlit `AppTest`.

The measured page execution included:

- Company information
- Financial ratios
- Profit & loss data
- Cash flow data
- KPI preparation
- Pandas processing
- Plotly chart generation
- Pros & Cons generation

### Results

| Ticker | Load Time | Requirement | Result |
|---|---:|---:|---|
| RELIANCE | 0.105 sec | < 3 sec | PASS |
| TCS | 0.085 sec | < 3 sec | PASS |
| INFY | 0.084 sec | < 3 sec | PASS |
| HDFCBANK | 0.080 sec | < 3 sec | PASS |
| ICICIBANK | 0.087 sec | < 3 sec | PASS |

**Average load time:** approximately 0.088 sec

**Slowest load:** RELIANCE at 0.105 sec

**Conclusion:** All 5 Company Profile loads completed substantially below the 3-second requirement.

---

## 3. End-to-End Integration Test

### Requirement

Run Streamlit and FastAPI simultaneously and verify:

- No port conflict
- Streamlit dashboard starts successfully
- FastAPI remains available
- Dashboard loads data correctly

### Services

| Service | Port | Result |
|---|---:|---|
| FastAPI | 8000 | PASS |
| Streamlit | 8501 | PASS |

### Verification

FastAPI was running on port 8000 and the Screener endpoint returned HTTP 200 responses during the concurrent load test.

Streamlit successfully started on port 8501:

`http://localhost:8501`

The Company Profile screen was manually verified and successfully displayed:

1. Company Information
2. KPI Metrics
3. Revenue & Net Profit chart
4. ROE & ROCE chart
5. Pros & Cons

**Conclusion:** FastAPI and Streamlit operated simultaneously without port conflicts, and the dashboard successfully loaded company data and visualisations.

---

## 4. SQLite Query Optimisation

Existing composite indexes were checked on the major financial tables.

| Table | Existing Index | Status |
|---|---|---|
| profitandloss | idx_profitandloss_company_year | Present |
| balancesheet | idx_balancesheet_company_year | Present |
| cashflow | idx_cashflow_company_year | Present |
| financial_ratios | idx_financial_ratios_company_year | Present |

These indexes cover the frequently used `company_id` and `year` query fields.

**Conclusion:** SQLite query optimisation was already implemented. No additional indexes were required during Day 43 testing.

---

## 5. Performance Notes / Bottlenecks

### Observed Warnings

Streamlit displayed deprecation warnings for:

`use_container_width`

Streamlit recommends replacing this with the newer `width` parameter.

These warnings did not cause test failures or prevent the dashboard from loading.

A Streamlit warning was also observed for the `roe_min` widget because a default value and Session State value were both being set.

This was a warning only and did not prevent the dashboard or Screener page from executing.

### Performance Bottlenecks

No performance bottleneck affecting the Day 43 acceptance criteria was identified.

The measured results were substantially below the required limits:

- Screener API: 0.274 sec total for 10 concurrent requests
- Company Profile: maximum 0.105 sec per tested ticker
- Target limits: 10 sec and 3 sec respectively

The observed Streamlit warnings are maintenance items rather than performance blockers.

---

## 6. Day 43 Final Result

**STATUS: PASS — DAY 43 COMPLETED**

All Day 43 performance and integration acceptance criteria were verified successfully.

- [x] 10 concurrent Screener API calls completed within 10 seconds
- [x] Company Profile tested for 5 tickers, each under 3 seconds
- [x] Streamlit and FastAPI ran simultaneously without port conflicts
- [x] Dashboard data and visualisations verified successfully
- [x] Performance findings documented
- [x] Existing SQLite indexes verified
