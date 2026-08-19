import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

# ---------------------------------------------------------------------
# Project path
# ---------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from src.dashboard.utils.db import get_connection

# ---------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------

st.title("Sector Analysis")

st.markdown(
    "Compare companies within a sector using revenue, ROE and market capitalization."
)


# ---------------------------------------------------------------------
# Load sector analysis data
# ---------------------------------------------------------------------


@st.cache_data(ttl=600)
def get_sector_analysis_data(year=2024):
    conn = get_connection()

    try:
        query = """
            WITH latest_ratios AS (
                SELECT
                    fr.*,
                    ROW_NUMBER() OVER (
                        PARTITION BY fr.company_id, fr.year
                        ORDER BY fr.rowid DESC
                    ) AS rn
                FROM financial_ratios fr
                WHERE fr.year = ?
            ),

            latest_market AS (
                SELECT
                    mc.*,
                    ROW_NUMBER() OVER (
                        PARTITION BY mc.company_id, mc.year
                        ORDER BY mc.rowid DESC
                    ) AS rn
                FROM market_cap mc
                WHERE mc.year = ?
            )

            SELECT
                fr.company_id,
                c.company_name,

                s.broad_sector,
                s.sub_sector,

                fr.return_on_equity_pct,
                fr.net_profit_margin_pct,
                fr.operating_profit_margin_pct,
                fr.revenue_cagr_5yr,

                mc.market_cap_crore,

                pl.sales AS revenue

            FROM latest_ratios fr

            LEFT JOIN companies c
                ON fr.company_id = c.id

            LEFT JOIN sectors s
                ON fr.company_id = s.company_id

            LEFT JOIN latest_market mc
                ON fr.company_id = mc.company_id
                AND fr.year = mc.year
                AND mc.rn = 1

            LEFT JOIN profitandloss pl
                ON fr.company_id = pl.company_id
                AND CAST(substr(fr.year, -4) AS INTEGER)
                    = CAST(substr(pl.year, -4) AS INTEGER)

            WHERE fr.rn = 1

            ORDER BY c.company_name
        """

        return pd.read_sql_query(
            query,
            conn,
            params=[str(year), str(year)],
        )

    finally:
        conn.close()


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
st.sidebar.caption(f"Dashboard Year: {selected_year}")


# ---------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------

df = get_sector_analysis_data(selected_year)


if df.empty:
    st.warning(f"No sector data available for {selected_year}.")
    st.stop()


# ---------------------------------------------------------------------
# Clean numeric columns
# ---------------------------------------------------------------------

numeric_columns = [
    "return_on_equity_pct",
    "net_profit_margin_pct",
    "operating_profit_margin_pct",
    "revenue_cagr_5yr",
    "market_cap_crore",
    "revenue",
]

for column in numeric_columns:
    if column in df.columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )


# ---------------------------------------------------------------------
# Clean sector fields
# ---------------------------------------------------------------------

df["broad_sector"] = df["broad_sector"].fillna("Unknown").astype(str)

df["sub_sector"] = df["sub_sector"].fillna("Unknown").astype(str)

df["company_name"] = df["company_name"].fillna(df["company_id"])


# ---------------------------------------------------------------------
# Remove duplicate company/year records
# ---------------------------------------------------------------------

df = df.drop_duplicates(subset=["company_id"]).reset_index(drop=True)


# ---------------------------------------------------------------------
# Sector selector
# ---------------------------------------------------------------------

st.subheader("Sector Selection")

sector_options = sorted(df["broad_sector"].dropna().unique().tolist())

selected_sector = st.selectbox(
    "Select Sector",
    sector_options,
)


sector_df = df[df["broad_sector"] == selected_sector].copy()


if sector_df.empty:
    st.warning(f"No companies available in {selected_sector}.")
    st.stop()


st.caption(f"{len(sector_df)} companies in {selected_sector}")


# ---------------------------------------------------------------------
# Sector summary
# ---------------------------------------------------------------------

st.subheader(f"{selected_sector} — Company Comparison")


# ---------------------------------------------------------------------
# Bubble chart
# ---------------------------------------------------------------------

chart_df = sector_df.dropna(
    subset=[
        "revenue",
        "return_on_equity_pct",
        "market_cap_crore",
    ]
).copy()


if chart_df.empty:
    st.warning(
        "Insufficient Revenue, ROE or Market Cap data to display the bubble chart."
    )
else:
    fig_bubble = px.scatter(
        chart_df,
        x="revenue",
        y="return_on_equity_pct",
        size="market_cap_crore",
        color="sub_sector",
        hover_name="company_name",
        hover_data={
            "company_id": True,
            "revenue": ":,.2f",
            "return_on_equity_pct": ":.2f",
            "market_cap_crore": ":,.2f",
            "sub_sector": True,
        },
        title=(f"{selected_sector} — Revenue vs ROE ({selected_year})"),
        labels={
            "revenue": "Revenue",
            "return_on_equity_pct": "ROE (%)",
            "market_cap_crore": "Market Cap",
            "sub_sector": "Sub-sector",
        },
        size_max=55,
    )

    fig_bubble.update_layout(
        height=600,
        margin={"l": 20, "r": 20, "t": 60, "b": 20},
    )

    st.plotly_chart(
        fig_bubble,
        use_container_width=True,
    )


# ---------------------------------------------------------------------
# Sector median KPIs
# ---------------------------------------------------------------------

st.subheader(f"{selected_sector} — Median KPIs")


median_metrics = {
    "ROE": "return_on_equity_pct",
    "Net Profit Margin": "net_profit_margin_pct",
    "Operating Profit Margin": "operating_profit_margin_pct",
    "Revenue CAGR 5yr": "revenue_cagr_5yr",
}


median_data = []

for metric_name, column in median_metrics.items():
    if column not in sector_df.columns:
        continue

    value = sector_df[column].median()

    median_data.append(
        {
            "Metric": metric_name,
            "Median": value,
        }
    )


median_df = pd.DataFrame(median_data)


if median_df.empty:
    st.info("No KPI data available.")
else:
    fig_median = px.bar(
        median_df,
        x="Metric",
        y="Median",
        text="Median",
        title=(f"Sector Median Financial Metrics — {selected_sector}"),
    )

    fig_median.update_traces(
        texttemplate="%{text:.2f}",
        textposition="outside",
    )

    fig_median.update_layout(
        height=450,
        yaxis_title="Median Value",
        xaxis_title="Metric",
        margin={
            "l": 20,
            "r": 20,
            "t": 70,
            "b": 30,
        },
    )

    st.plotly_chart(
        fig_median,
        use_container_width=True,
    )


# ---------------------------------------------------------------------
# Company table
# ---------------------------------------------------------------------

with st.expander(f"View {selected_sector} Companies"):
    display_columns = [
        "company_id",
        "company_name",
        "sub_sector",
        "revenue",
        "return_on_equity_pct",
        "market_cap_crore",
        "revenue_cagr_5yr",
    ]

    display_columns = [
        column for column in display_columns if column in sector_df.columns
    ]

    display_df = sector_df[display_columns].copy()

    display_df = display_df.rename(
        columns={
            "company_id": "Ticker",
            "company_name": "Company",
            "sub_sector": "Sub-sector",
            "revenue": "Revenue",
            "return_on_equity_pct": "ROE",
            "market_cap_crore": "Market Cap",
            "revenue_cagr_5yr": "Revenue CAGR 5yr",
        }
    )

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
    )
