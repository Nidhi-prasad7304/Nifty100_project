import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------
# Project path
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from src.dashboard.utils.db import (
    get_cf,
    get_companies,
    get_pl,
    get_ratios,
)

# ---------------------------------------------------------
# Page title
# ---------------------------------------------------------

st.title("Company Profile")

st.markdown("Search for a Nifty 100 company using its name or NSE ticker.")


# ---------------------------------------------------------
# Load companies
# ---------------------------------------------------------

companies = get_companies()

if companies.empty:
    st.warning("No company data available.")
    st.stop()


# ---------------------------------------------------------
# Company search
# ---------------------------------------------------------

search_text = st.text_input(
    "Search Company", placeholder="Enter company name or NSE ticker..."
)


# ---------------------------------------------------------
# Filter companies
# ---------------------------------------------------------

if search_text:
    search_text = search_text.strip().lower()

    matches = companies[
        companies["company_id"]
        .fillna("")
        .str.lower()
        .str.contains(search_text, regex=False)
        | companies["company_name"]
        .fillna("")
        .str.lower()
        .str.contains(search_text, regex=False)
    ]

else:
    matches = companies


if matches.empty:
    st.warning("Ticker not found — please try another.")

    st.stop()


# ---------------------------------------------------------
# Company selection
# ---------------------------------------------------------

company_options = {
    f"{row.company_name} ({row.company_id})": row.company_id
    for _, row in matches.iterrows()
}


selected_company_label = st.selectbox("Select Company", list(company_options.keys()))

selected_company_id = company_options[selected_company_label]


# ---------------------------------------------------------
# Company information
# ---------------------------------------------------------

company_row = companies[companies["company_id"] == selected_company_id].iloc[0]


company_name = company_row["company_name"]

broad_sector = company_row.get("broad_sector", "N/A")

sub_sector = company_row.get("sub_sector", "N/A")

about_company = company_row.get("about_company", "No company description available.")

company_logo = company_row.get("company_logo", None)


st.markdown("---")

st.subheader("Company Information")


# ---------------------------------------------------------
# Company card
# ---------------------------------------------------------

if pd.notna(company_logo) and str(company_logo).strip():
    col_logo, col_info = st.columns([1, 4])

    with col_logo:
        st.image(company_logo, width=100)

    with col_info:
        st.markdown(f"## {company_name}")

else:
    st.markdown(f"## {company_name}")


st.write(about_company)

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown(f"**NSE Ticker:** {selected_company_id}")

with col2:
    st.markdown(f"**Sector:** {broad_sector}")

with col3:
    st.markdown(f"**Sub-sector:** {sub_sector}")


# ---------------------------------------------------------
# Load financial data
# ---------------------------------------------------------

ratios = get_ratios(selected_company_id)
pl = get_pl(selected_company_id)
cf = get_cf(selected_company_id)


if ratios.empty:
    st.warning("No financial ratio data available for this company.")

    st.stop()


# ---------------------------------------------------------
# Latest financial year
# ---------------------------------------------------------

ratios = ratios.copy()

ratios["_year_numeric"] = pd.to_numeric(ratios["year"], errors="coerce")

latest_year = ratios["_year_numeric"].max()

latest_ratios = ratios[ratios["_year_numeric"] == latest_year].copy()


# If multiple records exist for the latest year,
# use the last available record returned by DB.

latest = latest_ratios.iloc[-1]


# ---------------------------------------------------------
# KPI values
# ---------------------------------------------------------

roe = latest.get("return_on_equity_pct")

roce = latest.get("return_on_capital_employed_pct")

if pd.isna(roce):
    roce = latest.get("roce_percentage")


npm = latest.get("net_profit_margin_pct")

de = latest.get("debt_to_equity")

revenue_cagr = latest.get("revenue_cagr_5yr")


# ---------------------------------------------------------
# FCF
# ---------------------------------------------------------

fcf = None

if not cf.empty:
    cf_temp = cf.copy()

    cf_temp["_year_numeric"] = pd.to_numeric(cf_temp["year"], errors="coerce")

    latest_cf_year = cf_temp["_year_numeric"].max()

    latest_cf = cf_temp[cf_temp["_year_numeric"] == latest_cf_year]

    if not latest_cf.empty:
        fcf = latest_cf.iloc[-1].get("fcf")


# ---------------------------------------------------------
# KPI section
# ---------------------------------------------------------

st.markdown("---")

st.subheader(f"Key Financial Metrics — {int(latest_year)}")


col1, col2, col3 = st.columns(3)
col4, col5, col6 = st.columns(3)


def format_percent(value):
    if pd.isna(value):
        return "N/A"

    return f"{value:.2f}%"


def format_number(value):
    if pd.isna(value):
        return "N/A"

    return f"{value:,.2f}"


with col1:
    st.metric("ROE", format_percent(roe))

with col2:
    st.metric("ROCE", format_percent(roce))

with col3:
    st.metric("Net Profit Margin", format_percent(npm))

with col4:
    st.metric("D/E", format_number(de))

with col5:
    st.metric("Revenue CAGR 5yr", format_percent(revenue_cagr))

with col6:
    st.metric("FCF", format_number(fcf))


# ---------------------------------------------------------
# Revenue & Net Profit chart
# ---------------------------------------------------------

st.markdown("---")

st.subheader("Revenue & Net Profit — 10 Year Trend")


if not pl.empty:
    pl_chart = pl.copy()

    pl_chart["_year_numeric"] = pd.to_numeric(pl_chart["year"], errors="coerce")

    pl_chart = (
        pl_chart.dropna(subset=["_year_numeric"])
        .sort_values("_year_numeric")
        .drop_duplicates(subset=["_year_numeric"], keep="last")
        .tail(10)
    )

    fig = go.Figure()

    fig.add_trace(
        go.Bar(x=pl_chart["_year_numeric"], y=pl_chart["sales"], name="Revenue")
    )

    fig.add_trace(
        go.Bar(x=pl_chart["_year_numeric"], y=pl_chart["net_profit"], name="Net Profit")
    )

    fig.update_layout(
        barmode="group",
        xaxis_title="Year",
        yaxis_title="Amount",
        height=500,
        hovermode="x unified",
    )

    st.plotly_chart(fig, use_container_width=True)

else:
    st.info("Revenue and profit history is not available.")


# ---------------------------------------------------------
# ROE & ROCE chart
# ---------------------------------------------------------

st.subheader("ROE & ROCE — 10 Year Trend")


ratio_chart = ratios.copy()

ratio_chart = (
    ratio_chart.dropna(subset=["_year_numeric"])
    .sort_values("_year_numeric")
    .drop_duplicates(subset=["_year_numeric"], keep="last")
    .tail(10)
)


if not ratio_chart.empty:
    fig_ratio = go.Figure()

    fig_ratio.add_trace(
        go.Scatter(
            x=ratio_chart["_year_numeric"],
            y=ratio_chart["return_on_equity_pct"],
            mode="lines+markers",
            name="ROE",
        )
    )

    roce_column = None

    if "return_on_capital_employed_pct" in ratio_chart.columns:
        roce_column = "return_on_capital_employed_pct"

    elif "roce_percentage" in ratio_chart.columns:
        roce_column = "roce_percentage"

    if roce_column:
        fig_ratio.add_trace(
            go.Scatter(
                x=ratio_chart["_year_numeric"],
                y=ratio_chart[roce_column],
                mode="lines+markers",
                name="ROCE",
            )
        )

    fig_ratio.update_layout(
        xaxis_title="Year",
        yaxis_title="Percentage",
        height=500,
        hovermode="x unified",
    )

    st.plotly_chart(fig_ratio, use_container_width=True)

else:
    st.info("ROE and ROCE history is not available.")


# ---------------------------------------------------------
# Pros & Cons
# ---------------------------------------------------------

st.markdown("---")

st.subheader("Pros & Cons")


pros = []
cons = []


# ROE
if pd.notna(roe):
    if roe >= 15:
        pros.append(f"Strong ROE of {roe:.2f}%")

    elif roe < 10:
        cons.append(f"Low ROE of {roe:.2f}%")


# ROCE
if pd.notna(roce):
    if roce >= 15:
        pros.append(f"Healthy ROCE of {roce:.2f}%")

    elif roce < 10:
        cons.append(f"Low ROCE of {roce:.2f}%")


# Debt
if pd.notna(de):
    if de <= 0.5:
        pros.append(f"Low debt-to-equity ratio of {de:.2f}")

    elif de >= 2:
        cons.append(f"High debt-to-equity ratio of {de:.2f}")


# Revenue growth
if pd.notna(revenue_cagr):
    if revenue_cagr >= 10:
        pros.append(f"Strong 5-year revenue CAGR of {revenue_cagr:.2f}%")

    elif revenue_cagr < 5:
        cons.append(f"Low 5-year revenue CAGR of {revenue_cagr:.2f}%")


# FCF
if pd.notna(fcf):
    if fcf > 0:
        pros.append(f"Positive free cash flow of {fcf:,.2f}")

    else:
        cons.append(f"Negative free cash flow of {fcf:,.2f}")


col1, col2 = st.columns(2)


with col1:
    st.markdown("### ✅ Pros")

    if pros:
        for item in pros:
            st.success(item)

    else:
        st.info("No major positive signals identified.")


with col2:
    st.markdown("### ❌ Cons")

    if cons:
        for item in cons:
            st.error(item)

    else:
        st.info("No major negative signals identified.")
