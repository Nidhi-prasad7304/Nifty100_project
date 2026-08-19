import sys
from pathlib import Path

import requests
import streamlit as st

# ---------------------------------------------------------------------
# Project path
# ---------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from src.dashboard.utils.db import get_screener_data

# ---------------------------------------------------------------------
# Page title
# ---------------------------------------------------------------------

st.title("Stock Screener")

st.markdown(
    "Filter Nifty 100 companies using financial quality, growth, valuation "
    "and leverage metrics."
)


# ---------------------------------------------------------------------
# Year selector
# ---------------------------------------------------------------------

years = list(range(2019, 2025))

selected_year = st.sidebar.selectbox(
    "Select Year",
    years,
    index=years.index(2024),
)

st.sidebar.markdown("---")


# ---------------------------------------------------------------------
# Load screener data
# ---------------------------------------------------------------------

df = get_screener_data(selected_year)

if df.empty:
    st.warning(f"No screener data available for {selected_year}.")
    st.stop()


# ---------------------------------------------------------------------
# Preset configurations
# ---------------------------------------------------------------------

PRESETS = {
    "Quality": {
        "roe_min": 15.0,
        "de_max": 2.0,
        "fcf_min": 0.0,
        "revenue_cagr_min": 10.0,
        "pat_cagr_min": 10.0,
        "opm_min": 15.0,
        "pe_max": 50.0,
        "pb_max": 8.0,
        "dividend_min": 0.0,
        "icr_min": 3.0,
    },
    "Value": {
        "roe_min": 10.0,
        "de_max": 2.0,
        "fcf_min": 0.0,
        "revenue_cagr_min": 0.0,
        "pat_cagr_min": 0.0,
        "opm_min": 10.0,
        "pe_max": 20.0,
        "pb_max": 3.0,
        "dividend_min": 1.0,
        "icr_min": 1.5,
    },
    "Growth": {
        "roe_min": 12.0,
        "de_max": 3.0,
        "fcf_min": 0.0,
        "revenue_cagr_min": 15.0,
        "pat_cagr_min": 15.0,
        "opm_min": 10.0,
        "pe_max": 80.0,
        "pb_max": 12.0,
        "dividend_min": 0.0,
        "icr_min": 2.0,
    },
    "Dividend": {
        "roe_min": 10.0,
        "de_max": 3.0,
        "fcf_min": 0.0,
        "revenue_cagr_min": 5.0,
        "pat_cagr_min": 5.0,
        "opm_min": 10.0,
        "pe_max": 40.0,
        "pb_max": 8.0,
        "dividend_min": 2.0,
        "icr_min": 2.0,
    },
    "Debt-Free": {
        "roe_min": 10.0,
        "de_max": 0.5,
        "fcf_min": 0.0,
        "revenue_cagr_min": 5.0,
        "pat_cagr_min": 5.0,
        "opm_min": 10.0,
        "pe_max": 50.0,
        "pb_max": 8.0,
        "dividend_min": 0.0,
        "icr_min": 3.0,
    },
    "Turnaround": {
        "roe_min": 5.0,
        "de_max": 4.0,
        "fcf_min": 0.0,
        "revenue_cagr_min": 5.0,
        "pat_cagr_min": 0.0,
        "opm_min": 5.0,
        "pe_max": 60.0,
        "pb_max": 6.0,
        "dividend_min": 0.0,
        "icr_min": 1.5,
    },
}


# ---------------------------------------------------------------------
# Preset buttons
# ---------------------------------------------------------------------

st.sidebar.subheader("Preset Screeners")

preset_cols = st.sidebar.columns(2)

for i, preset_name in enumerate(PRESETS):
    if preset_cols[i % 2].button(
        preset_name,
        use_container_width=True,
        key=f"preset_{preset_name}",
    ):
        preset = PRESETS[preset_name]

        for key, value in preset.items():
            st.session_state[key] = value

        st.session_state["active_preset"] = preset_name


# ---------------------------------------------------------------------
# Initialize slider state
# ---------------------------------------------------------------------

defaults = PRESETS["Quality"]

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ---------------------------------------------------------------------
# Sidebar filters
# ---------------------------------------------------------------------

st.sidebar.subheader("Filters")


roe_min = st.sidebar.slider(
    "ROE Min (%)",
    min_value=0.0,
    max_value=100.0,
    value=float(st.session_state["roe_min"]),
    step=1.0,
    key="roe_min",
)


de_max = st.sidebar.slider(
    "D/E Max",
    min_value=0.0,
    max_value=10.0,
    value=float(st.session_state["de_max"]),
    step=0.1,
    key="de_max",
)


fcf_min = st.sidebar.slider(
    "FCF Min (₹ Cr)",
    min_value=-20000.0,
    max_value=20000.0,
    value=float(st.session_state["fcf_min"]),
    step=500.0,
    key="fcf_min",
)


revenue_cagr_min = st.sidebar.slider(
    "Revenue CAGR Min (%)",
    min_value=-50.0,
    max_value=100.0,
    value=float(st.session_state["revenue_cagr_min"]),
    step=1.0,
    key="revenue_cagr_min",
)


pat_cagr_min = st.sidebar.slider(
    "PAT CAGR Min (%)",
    min_value=-50.0,
    max_value=100.0,
    value=float(st.session_state["pat_cagr_min"]),
    step=1.0,
    key="pat_cagr_min",
)


opm_min = st.sidebar.slider(
    "OPM Min (%)",
    min_value=0.0,
    max_value=100.0,
    value=float(st.session_state["opm_min"]),
    step=1.0,
    key="opm_min",
)


pe_max = st.sidebar.slider(
    "P/E Max",
    min_value=0.0,
    max_value=150.0,
    value=float(st.session_state["pe_max"]),
    step=1.0,
    key="pe_max",
)


pb_max = st.sidebar.slider(
    "P/B Max",
    min_value=0.0,
    max_value=30.0,
    value=float(st.session_state["pb_max"]),
    step=0.5,
    key="pb_max",
)


dividend_min = st.sidebar.slider(
    "Dividend Yield Min (%)",
    min_value=0.0,
    max_value=20.0,
    value=float(st.session_state["dividend_min"]),
    step=0.5,
    key="dividend_min",
)


icr_min = st.sidebar.slider(
    "ICR Min",
    min_value=0.0,
    max_value=50.0,
    value=float(st.session_state["icr_min"]),
    step=0.5,
    key="icr_min",
)


# ---------------------------------------------------------------------
# Apply filters
# ---------------------------------------------------------------------

filtered = df.copy()


def apply_min_filter(data, column, minimum):
    return data[data[column].isna() | (data[column] >= minimum)]


def apply_max_filter(data, column, maximum):
    return data[data[column].isna() | (data[column] <= maximum)]


filtered = apply_min_filter(
    filtered,
    "return_on_equity_pct",
    roe_min,
)

filtered = apply_max_filter(
    filtered,
    "debt_to_equity",
    de_max,
)

filtered = apply_min_filter(
    filtered,
    "free_cash_flow_cr",
    fcf_min,
)

filtered = apply_min_filter(
    filtered,
    "revenue_cagr_5yr",
    revenue_cagr_min,
)

filtered = apply_min_filter(
    filtered,
    "pat_cagr_5yr",
    pat_cagr_min,
)

filtered = apply_min_filter(
    filtered,
    "operating_profit_margin_pct",
    opm_min,
)

filtered = apply_max_filter(
    filtered,
    "pe_ratio",
    pe_max,
)

filtered = apply_max_filter(
    filtered,
    "pb_ratio",
    pb_max,
)

filtered = apply_min_filter(
    filtered,
    "dividend_yield_pct",
    dividend_min,
)

filtered = apply_min_filter(
    filtered,
    "interest_coverage",
    icr_min,
)


# ---------------------------------------------------------------------
# Result count
# ---------------------------------------------------------------------

st.subheader(f"{len(filtered)} companies match your filters")


# ---------------------------------------------------------------------
# Results table
# ---------------------------------------------------------------------

display_columns = [
    "company_id",
    "company_name",
    "broad_sector",
    "composite_quality_score",
    "return_on_equity_pct",
    "debt_to_equity",
    "free_cash_flow_cr",
    "revenue_cagr_5yr",
    "pat_cagr_5yr",
    "operating_profit_margin_pct",
    "interest_coverage",
    "pe_ratio",
    "pb_ratio",
    "dividend_yield_pct",
]


results = filtered[display_columns].copy()


results = results.rename(
    columns={
        "company_id": "Ticker",
        "company_name": "Company",
        "broad_sector": "Sector",
        "composite_quality_score": "Composite Score",
        "return_on_equity_pct": "ROE %",
        "debt_to_equity": "D/E",
        "free_cash_flow_cr": "FCF ₹ Cr",
        "revenue_cagr_5yr": "Revenue CAGR 5yr %",
        "pat_cagr_5yr": "PAT CAGR 5yr %",
        "operating_profit_margin_pct": "OPM %",
        "interest_coverage": "ICR",
        "pe_ratio": "P/E",
        "pb_ratio": "P/B",
        "dividend_yield_pct": "Dividend Yield %",
    }
)


results = results.sort_values(
    "Composite Score",
    ascending=False,
    na_position="last",
)


st.dataframe(
    results,
    use_container_width=True,
    hide_index=True,
)

# ---------------------------------------------------------------------
# Dashboard ↔ API Integration Verification
# ---------------------------------------------------------------------

st.markdown("---")
st.subheader("Dashboard ↔ API Integration Verification")

st.write("Verification filter: Minimum ROE = 15%")

try:
    api_response = requests.get(
        "http://127.0.0.1:8000/api/v1/screener",
        params={"min_roe": 15},
        timeout=10,
    )

    if api_response.status_code == 200:
        api_data = api_response.json()

        # API tickers
        api_tickers = sorted(
            {row.get("company_id") for row in api_data if row.get("company_id")}
        )

        # Dashboard tickers using the SAME min_roe=15 filter
        dashboard_api_test = df.copy()

        dashboard_api_test = dashboard_api_test[
            dashboard_api_test["return_on_equity_pct"].isna()
            | (dashboard_api_test["return_on_equity_pct"] >= 15)
        ]

        dashboard_tickers = sorted(
            set(dashboard_api_test["company_id"].dropna().astype(str).str.strip())
        )

        # Compare results
        missing_from_dashboard = sorted(set(api_tickers) - set(dashboard_tickers))

        extra_in_dashboard = sorted(set(dashboard_tickers) - set(api_tickers))

        col1, col2 = st.columns(2)

        with col1:
            st.metric(
                "API Unique Companies",
                len(api_tickers),
            )

        with col2:
            st.metric(
                "Dashboard Unique Companies",
                len(dashboard_tickers),
            )

        st.write(
            "Missing from Dashboard:",
            missing_from_dashboard,
        )

        st.write(
            "Extra in Dashboard:",
            extra_in_dashboard,
        )

        if (
            api_tickers == dashboard_tickers
            and not missing_from_dashboard
            and not extra_in_dashboard
        ):
            st.success("✅ Dashboard results match API results.")
        else:
            st.error("❌ Dashboard results do not match API results.")

    else:
        st.error(f"API request failed: HTTP {api_response.status_code}")

except requests.RequestException as exc:
    st.error(f"Could not connect to API: {exc}")

# ---------------------------------------------------------------------
# CSV download
# ---------------------------------------------------------------------

csv_data = results.to_csv(index=False).encode("utf-8")


st.download_button(
    label="Download Results as CSV",
    data=csv_data,
    file_name=f"nifty100_screener_{selected_year}.csv",
    mime="text/csv",
)
