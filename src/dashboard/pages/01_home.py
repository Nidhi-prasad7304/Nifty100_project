import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[3]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from src.dashboard.utils.db import get_home_data

st.title("Nifty 100 Analytics")

st.markdown("### Market Overview")

# ---------------------------------------------------------
# Year selector
# ---------------------------------------------------------

years = list(range(2019, 2025))

selected_year = st.sidebar.selectbox(
    "Select Year",
    years,
    index=years.index(2024),
)

st.sidebar.markdown("---")
st.sidebar.caption(f"Dashboard Year: {selected_year}")


# ---------------------------------------------------------
# Load data
# ---------------------------------------------------------

df = get_home_data(selected_year)


if df.empty:
    st.warning(f"No financial data available for {selected_year}.")
    st.stop()


# ---------------------------------------------------------
# KPI calculations
# ---------------------------------------------------------

average_roe = df["return_on_equity_pct"].mean()

median_pe = df["pe_ratio"].median()

median_de = df["debt_to_equity"].median()

total_companies = df["company_id"].nunique()

median_revenue_cagr = df["revenue_cagr_5yr"].median()

debt_free_count = df["debt_to_equity"].fillna(float("inf")).eq(0).sum()


# ---------------------------------------------------------
# KPI tiles
# ---------------------------------------------------------

col1, col2, col3 = st.columns(3)
col4, col5, col6 = st.columns(3)


with col1:
    st.metric("Average ROE", f"{average_roe:.2f}%" if pd.notna(average_roe) else "N/A")


with col2:
    st.metric("Median P/E", f"{median_pe:.2f}" if pd.notna(median_pe) else "N/A")


with col3:
    st.metric("Median D/E", f"{median_de:.2f}" if pd.notna(median_de) else "N/A")


with col4:
    st.metric("Total Companies", f"{total_companies}")


with col5:
    st.metric(
        "Median Revenue CAGR 5yr",
        f"{median_revenue_cagr:.2f}%" if pd.notna(median_revenue_cagr) else "N/A",
    )


with col6:
    st.metric("Debt-Free Companies", f"{debt_free_count}")


st.markdown("---")


# ---------------------------------------------------------
# Sector breakdown
# ---------------------------------------------------------

st.subheader("Sector Breakdown")

sector_counts = (
    df.groupby("broad_sector", dropna=False).size().reset_index(name="company_count")
)

sector_counts["broad_sector"] = sector_counts["broad_sector"].fillna("Unknown")


fig_sector = px.pie(
    sector_counts,
    names="broad_sector",
    values="company_count",
    hole=0.55,
    title=f"Companies by Sector — {selected_year}",
)

fig_sector.update_layout(
    height=500,
    margin={"l": 20, "r": 20, "t": 60, "b": 20},
)

st.plotly_chart(fig_sector, use_container_width=True)


# ---------------------------------------------------------
# Top 5 companies by composite quality score
# ---------------------------------------------------------

st.subheader(f"Top 5 Companies by Composite Quality Score — {selected_year}")

top5 = (
    df[
        [
            "company_id",
            "company_name",
            "broad_sector",
            "composite_quality_score",
        ]
    ]
    .dropna(subset=["composite_quality_score"])
    .sort_values("composite_quality_score", ascending=False)
    .head(5)
    .reset_index(drop=True)
)

top5.index = top5.index + 1

top5 = top5.rename(
    columns={
        "company_id": "Ticker",
        "company_name": "Company",
        "broad_sector": "Sector",
        "composite_quality_score": "Composite Score",
    }
)

st.dataframe(
    top5,
    use_container_width=True,
)
