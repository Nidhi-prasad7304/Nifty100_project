import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------------------
# Project path
# ---------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from src.dashboard.utils.db import get_companies, get_ratios

# ---------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------

st.title("Trend Analysis")

st.markdown("Analyze 10-year financial trends for a selected Nifty 100 company.")


# ---------------------------------------------------------------------
# Load companies
# ---------------------------------------------------------------------

companies = get_companies()

if companies.empty:
    st.warning("No company data available.")
    st.stop()


companies = (
    companies[
        [
            "company_id",
            "company_name",
            "broad_sector",
            "sub_sector",
        ]
    ]
    .drop_duplicates(subset=["company_id"])
    .sort_values("company_name")
    .reset_index(drop=True)
)


# ---------------------------------------------------------------------
# Company search
# ---------------------------------------------------------------------

st.subheader("Company Selection")

search_text = st.text_input(
    "Search Company",
    placeholder="Search by company name or NSE ticker...",
)


if search_text:
    search_text = search_text.strip().lower()

    filtered_companies = companies[
        companies["company_name"]
        .fillna("")
        .str.lower()
        .str.contains(search_text, na=False)
        | companies["company_id"]
        .fillna("")
        .str.lower()
        .str.contains(search_text, na=False)
    ]
else:
    filtered_companies = companies


if filtered_companies.empty:
    st.warning("No matching company found.")
    st.stop()


company_options = {
    f"{row.company_name} ({row.company_id})": row.company_id
    for _, row in filtered_companies.iterrows()
}


selected_company_label = st.selectbox(
    "Select Company",
    list(company_options.keys()),
)


selected_ticker = company_options[selected_company_label]


# ---------------------------------------------------------------------
# Company information
# ---------------------------------------------------------------------

company_row = companies[companies["company_id"] == selected_ticker].iloc[0]


st.caption(
    f"Sector: {company_row['broad_sector']} | Sub-sector: {company_row['sub_sector']}"
)


# ---------------------------------------------------------------------
# Load financial ratios
# ---------------------------------------------------------------------

ratios = get_ratios(selected_ticker)


if ratios.empty:
    st.warning(f"No financial ratio data available for {selected_ticker}.")
    st.stop()


# ---------------------------------------------------------------------
# Prepare year
# ---------------------------------------------------------------------

ratios["year_num"] = ratios["year"].astype(str).str.extract(r"((?:19|20)\d{2})")[0]


ratios["year_num"] = pd.to_numeric(
    ratios["year_num"],
    errors="coerce",
)


ratios = ratios.dropna(subset=["year_num"])


# ---------------------------------------------------------------------
# Metric configuration
# ---------------------------------------------------------------------

metric_columns = {
    "ROE": "return_on_equity_pct",
    "ROCE": "return_on_capital_employed_pct",
    "Net Profit Margin": "net_profit_margin_pct",
    "Operating Profit Margin": "operating_profit_margin_pct",
    "Debt-to-Equity": "debt_to_equity",
    "Revenue CAGR 5yr": "revenue_cagr_5yr",
    "PAT CAGR 5yr": "pat_cagr_5yr",
    "EPS CAGR 5yr": "eps_cagr_5yr",
    "Free Cash Flow": "free_cash_flow_cr",
}


available_metrics = [
    label for label, column in metric_columns.items() if column in ratios.columns
]


# ---------------------------------------------------------------------
# Metric selector
# ---------------------------------------------------------------------

st.subheader("Trend Metrics")

selected_metrics = st.multiselect(
    "Select up to 3 metrics",
    options=available_metrics,
    default=available_metrics[:2],
    max_selections=3,
)


if not selected_metrics:
    st.info("Select at least one metric to display the trend chart.")
    st.stop()


# ---------------------------------------------------------------------
# Last 10 years
# ---------------------------------------------------------------------

ratios = ratios.sort_values("year_num").drop_duplicates(
    subset=["year_num"],
    keep="last",
)


trend_df = ratios.tail(10).copy()


if trend_df.empty:
    st.warning("Not enough historical data for trend analysis.")
    st.stop()


# ---------------------------------------------------------------------
# Chart
# ---------------------------------------------------------------------

st.subheader(f"10-Year Financial Trend — {company_row['company_name']}")


fig = go.Figure()


for metric in selected_metrics:
    column = metric_columns[metric]

    if column not in trend_df.columns:
        continue

    values = pd.to_numeric(
        trend_df[column],
        errors="coerce",
    )

    years = trend_df["year_num"].astype(int)

    # -------------------------------------------------------------
    # Calculate YoY percentage change
    # -------------------------------------------------------------

    yoy = values.pct_change() * 100

    # -------------------------------------------------------------
    # Build annotations
    # -------------------------------------------------------------

    text_labels = []

    for value, change in zip(values, yoy):
        if pd.isna(value):
            text_labels.append("")
            continue

        if pd.isna(change):
            text_labels.append("")
        else:
            text_labels.append(f"{change:+.1f}%")

    # -------------------------------------------------------------
    # Add metric line
    # -------------------------------------------------------------

    fig.add_trace(
        go.Scatter(
            x=years,
            y=values,
            mode="lines+markers+text",
            name=metric,
            text=text_labels,
            textposition="top center",
            connectgaps=False,
            hovertemplate=(
                f"<b>{metric}</b><br>Year: %{{x}}<br>Value: %{{y:.2f}}<extra></extra>"
            ),
        )
    )


# ---------------------------------------------------------------------
# Chart layout
# ---------------------------------------------------------------------

fig.update_layout(
    height=600,
    hovermode="x unified",
    xaxis={
        "title": "Year",
        "dtick": 1,
    },
    yaxis={
        "title": "Metric Value",
    },
    legend={
        "title": "Metrics",
        "orientation": "h",
        "yanchor": "bottom",
        "y": 1.02,
        "xanchor": "left",
        "x": 0,
    },
    margin={"l": 20, "r": 20, "t": 60, "b": 20},
)


st.plotly_chart(
    fig,
    use_container_width=True,
)


# ---------------------------------------------------------------------
# Historical data table
# ---------------------------------------------------------------------

with st.expander("View Historical Data"):
    display_df = trend_df[
        ["year_num"]
        + [
            metric_columns[m]
            for m in selected_metrics
            if metric_columns[m] in trend_df.columns
        ]
    ].copy()

    display_df = display_df.rename(
        columns={
            "year_num": "Year",
            **{
                metric_columns[m]: m
                for m in selected_metrics
                if metric_columns[m] in trend_df.columns
            },
        }
    )

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
    )
