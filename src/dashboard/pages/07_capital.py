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

st.title("Capital Allocation Map")

st.markdown("### Nifty 100 companies grouped by capital allocation pattern")


# ---------------------------------------------------------------------
# Load capital allocation data
# ---------------------------------------------------------------------


@st.cache_data(ttl=600)
def get_capital_data(year=2024):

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

                c.id AS company_id,
                c.company_name,

                s.broad_sector,
                s.sub_sector,

                fr.return_on_equity_pct,
                fr.debt_to_equity,
                fr.free_cash_flow_cr,
                fr.revenue_cagr_5yr,
                fr.pat_cagr_5yr,
                fr.operating_profit_margin_pct,
                fr.interest_coverage,
                fr.debt_declining,
                fr.composite_quality_score,

                mc.market_cap_crore

            FROM companies c

            LEFT JOIN sectors s
                ON c.id = s.company_id

            LEFT JOIN latest_ratios fr
                ON c.id = fr.company_id
                AND fr.rn = 1

            LEFT JOIN latest_market mc
                ON c.id = mc.company_id
                AND mc.rn = 1

            ORDER BY c.id
        """

        return pd.read_sql_query(query, conn, params=[str(year), str(year)])

    finally:
        conn.close()


df = get_capital_data(2024)


if df.empty:
    st.warning("No company data available.")
    st.stop()


# ---------------------------------------------------------------------
# Numeric conversion
# ---------------------------------------------------------------------

numeric_columns = [
    "return_on_equity_pct",
    "debt_to_equity",
    "free_cash_flow_cr",
    "revenue_cagr_5yr",
    "pat_cagr_5yr",
    "operating_profit_margin_pct",
    "interest_coverage",
    "composite_quality_score",
    "market_cap_crore",
]

for column in numeric_columns:
    if column in df.columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")


# ---------------------------------------------------------------------
# Capital allocation classification
# ---------------------------------------------------------------------


def classify_capital_allocation(row):

    roe = row["return_on_equity_pct"]
    de = row["debt_to_equity"]
    fcf = row["free_cash_flow_cr"]
    revenue_growth = row["revenue_cagr_5yr"]
    pat_growth = row["pat_cagr_5yr"]
    opm = row["operating_profit_margin_pct"]

    # -------------------------------------------------------------
    # Handle missing values
    # -------------------------------------------------------------

    roe = 0 if pd.isna(roe) else roe
    de = 999 if pd.isna(de) else de
    fcf = 0 if pd.isna(fcf) else fcf
    revenue_growth = 0 if pd.isna(revenue_growth) else revenue_growth
    pat_growth = 0 if pd.isna(pat_growth) else pat_growth
    opm = 0 if pd.isna(opm) else opm

    # -------------------------------------------------------------
    # 1. High-Growth Reinvestors
    # -------------------------------------------------------------

    if revenue_growth >= 15 and pat_growth >= 10 and fcf > 0:
        return "High-Growth Reinvestors"

    # -------------------------------------------------------------
    # 2. Quality Compounders
    # -------------------------------------------------------------

    if roe >= 20 and revenue_growth >= 10 and fcf > 0 and de < 1.5:
        return "Quality Compounders"

    # -------------------------------------------------------------
    # 3. Cash-Generating Compounders
    # -------------------------------------------------------------

    if roe >= 15 and revenue_growth >= 8 and fcf > 0:
        return "Cash-Generating Compounders"

    # -------------------------------------------------------------
    # 4. Conservative Cash Generators
    # -------------------------------------------------------------

    if roe >= 15 and fcf > 0 and de < 0.5:
        return "Conservative Cash Generators"

    # -------------------------------------------------------------
    # 5. Leveraged Growth
    # -------------------------------------------------------------

    if revenue_growth >= 10 and de >= 1.5:
        return "Leveraged Growth"

    # -------------------------------------------------------------
    # 6. Capital-Intensive Businesses
    # -------------------------------------------------------------

    if de >= 1.5 or (fcf < 0 and opm >= 10):
        return "Capital-Intensive Businesses"

    # -------------------------------------------------------------
    # 7. Turnaround / Restructuring
    # -------------------------------------------------------------

    if roe < 8 or (fcf < 0 and revenue_growth < 5):
        return "Turnaround / Restructuring"

    # -------------------------------------------------------------
    # 8. Mature / Defensive Allocators
    # -------------------------------------------------------------

    return "Mature / Defensive Allocators"


df["capital_pattern"] = df.apply(classify_capital_allocation, axis=1)


# ---------------------------------------------------------------------
# Pattern order
# ---------------------------------------------------------------------

pattern_order = [
    "Quality Compounders",
    "High-Growth Reinvestors",
    "Cash-Generating Compounders",
    "Conservative Cash Generators",
    "Capital-Intensive Businesses",
    "Leveraged Growth",
    "Turnaround / Restructuring",
    "Mature / Defensive Allocators",
]


# ---------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------

pattern_counts = (
    df["capital_pattern"]
    .value_counts()
    .reindex(pattern_order, fill_value=0)
    .reset_index()
)

pattern_counts.columns = [
    "Capital Pattern",
    "Companies",
]


st.subheader("Capital Allocation Summary")

st.dataframe(
    pattern_counts,
    use_container_width=True,
    hide_index=True,
)


# ---------------------------------------------------------------------
# Treemap
# ---------------------------------------------------------------------

st.subheader("Capital Allocation Map")


treemap_df = df.copy()

treemap_df["market_cap_crore"] = treemap_df["market_cap_crore"].fillna(1).clip(lower=1)


fig = px.treemap(
    treemap_df,
    path=[
        "capital_pattern",
        "company_name",
    ],
    values="market_cap_crore",
    color="capital_pattern",
    hover_data={
        "company_id": True,
        "broad_sector": True,
        "market_cap_crore": ":,.0f",
        "return_on_equity_pct": ":.2f",
        "debt_to_equity": ":.2f",
        "revenue_cagr_5yr": ":.2f",
        "free_cash_flow_cr": ":,.0f",
    },
)


fig.update_layout(
    height=700,
    margin={"l": 20, "r": 20, "t": 60, "b": 20},
)


fig.update_traces(
    textinfo="label+value",
)


st.plotly_chart(
    fig,
    use_container_width=True,
)


# ---------------------------------------------------------------------
# Pattern selection
# ---------------------------------------------------------------------

st.subheader("Companies by Capital Allocation Pattern")


selected_pattern = st.selectbox(
    "Select Capital Allocation Pattern",
    pattern_order,
)


selected = (
    df[df["capital_pattern"] == selected_pattern][
        [
            "company_id",
            "company_name",
            "broad_sector",
            "sub_sector",
            "return_on_equity_pct",
            "debt_to_equity",
            "revenue_cagr_5yr",
            "pat_cagr_5yr",
            "free_cash_flow_cr",
            "market_cap_crore",
            "composite_quality_score",
        ]
    ]
    .sort_values(
        "composite_quality_score",
        ascending=False,
        na_position="last",
    )
    .reset_index(drop=True)
)


# ---------------------------------------------------------------------
# Pattern count
# ---------------------------------------------------------------------

st.write(f"**{len(selected)} companies** match **{selected_pattern}**.")


# ---------------------------------------------------------------------
# Display company list
# ---------------------------------------------------------------------

selected = selected.rename(
    columns={
        "company_id": "Ticker",
        "company_name": "Company",
        "broad_sector": "Sector",
        "sub_sector": "Sub-sector",
        "return_on_equity_pct": "ROE",
        "debt_to_equity": "D/E",
        "revenue_cagr_5yr": "Revenue CAGR 5yr",
        "pat_cagr_5yr": "PAT CAGR 5yr",
        "free_cash_flow_cr": "FCF",
        "market_cap_crore": "Market Cap",
        "composite_quality_score": "Composite Score",
    }
)


st.dataframe(
    selected,
    use_container_width=True,
    hide_index=True,
)
