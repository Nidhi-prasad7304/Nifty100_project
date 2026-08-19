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


from src.dashboard.utils.db import get_peers

# ---------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------

st.title("Peer Comparison")

st.markdown(
    "Compare a selected company against companies in its peer group "
    "using key financial metrics."
)


# ---------------------------------------------------------------------
# Peer groups
# ---------------------------------------------------------------------

PEER_GROUPS = [
    "Automobiles",
    "Consumer Finance",
    "FMCG",
    "IT Services",
    "Life Insurance",
    "Oil & Gas",
    "Pharmaceuticals",
    "Power & Utilities",
    "Private Banks",
    "Public Sector Banks",
    "Steel",
]


# ---------------------------------------------------------------------
# Eight required peer metrics
# ---------------------------------------------------------------------

METRIC_MAPPING = {
    "ROE": "ROE",
    "ROCE": "ROCE",
    "Net Profit Margin": "Net Profit Margin",
    "D/E": "D/E",
    "Revenue CAGR 5yr": "Revenue CAGR 5yr",
    "PAT CAGR 5yr": "PAT CAGR 5yr",
    "FCF": "FCF",
    "Interest Coverage": "Interest Coverage",
}


# ---------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------

st.sidebar.subheader("Peer Selection")

selected_group = st.sidebar.selectbox(
    "Peer Group",
    PEER_GROUPS,
)


# ---------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------

peer_df = get_peers(selected_group)


if peer_df.empty:
    st.warning(f"No peer data available for {selected_group}.")
    st.stop()


# ---------------------------------------------------------------------
# Clean data
# ---------------------------------------------------------------------

peer_df["metric"] = peer_df["metric"].astype(str).str.strip()

peer_df["value"] = pd.to_numeric(
    peer_df["value"],
    errors="coerce",
)


# ---------------------------------------------------------------------
# Company list
# ---------------------------------------------------------------------

company_lookup = (
    peer_df[
        [
            "company_id",
            "company_name",
        ]
    ]
    .drop_duplicates()
    .sort_values("company_name")
)


if company_lookup.empty:
    st.warning("No companies found in this peer group.")
    st.stop()


# ---------------------------------------------------------------------
# Company selector
# ---------------------------------------------------------------------

selected_company = st.selectbox(
    "Select Company",
    company_lookup["company_id"].tolist(),
    format_func=lambda ticker: (
        company_lookup.loc[
            company_lookup["company_id"] == ticker,
            "company_name",
        ].iloc[0]
        + f" ({ticker})"
    ),
)


selected_company_name = company_lookup.loc[
    company_lookup["company_id"] == selected_company,
    "company_name",
].iloc[0]


st.subheader(f"{selected_company_name} vs {selected_group}")


# =====================================================================
# RADAR CHART
# =====================================================================

st.subheader("Peer Comparison Radar")


radar_data = []


for label, db_metric in METRIC_MAPPING.items():
    metric_rows = peer_df[peer_df["metric"] == db_metric]

    if metric_rows.empty:
        continue

    company_value = metric_rows.loc[
        metric_rows["company_id"] == selected_company,
        "value",
    ]

    peer_average = metric_rows["value"].mean()

    if company_value.empty:
        continue

    company_value = company_value.iloc[0]

    if pd.isna(company_value):
        continue

    if pd.isna(peer_average):
        continue

    radar_data.append(
        {
            "metric": label,
            "company": float(company_value),
            "peer_average": float(peer_average),
        }
    )


radar_df = pd.DataFrame(radar_data)


if radar_df.empty:
    st.info("Not enough data available to generate the radar chart.")

else:
    metrics = radar_df["metric"].tolist()

    company_values = radar_df["company"].tolist()

    peer_values = radar_df["peer_average"].tolist()

    # Close the radar polygon
    metrics += [metrics[0]]
    company_values += [company_values[0]]
    peer_values += [peer_values[0]]

    fig = go.Figure()

    # Selected company
    fig.add_trace(
        go.Scatterpolar(
            r=company_values,
            theta=metrics,
            fill="toself",
            name=selected_company_name,
        )
    )

    # Peer average
    fig.add_trace(
        go.Scatterpolar(
            r=peer_values,
            theta=metrics,
            fill="toself",
            name=f"{selected_group} Average",
        )
    )

    fig.update_layout(
        polar={
            "radialaxis": {
                "visible": True,
            }
        },
        showlegend=True,
        height=600,
        margin={"l": 20, "r": 20, "t": 60, "b": 20},
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
    )


# =====================================================================
# KPI TABLE
# =====================================================================

st.subheader(f"{selected_group} — Company Metrics")


table_rows = []


for company_id, company_data in peer_df.groupby(
    "company_id",
    sort=False,
):
    company_name = company_data["company_name"].iloc[0]

    row = {
        "Ticker": company_id,
        "Company": company_name,
    }

    for label, db_metric in METRIC_MAPPING.items():
        value = company_data.loc[
            company_data["metric"] == db_metric,
            "value",
        ]

        if value.empty:
            row[label] = None
        else:
            row[label] = value.iloc[0]

    table_rows.append(row)


comparison_df = pd.DataFrame(table_rows)


# ---------------------------------------------------------------------
# Put selected company first
# ---------------------------------------------------------------------

comparison_df["_benchmark"] = comparison_df["Ticker"] == selected_company


comparison_df = (
    comparison_df.sort_values(
        "_benchmark",
        ascending=False,
    )
    .drop(columns="_benchmark")
    .reset_index(drop=True)
)


# ---------------------------------------------------------------------
# Numeric formatting
# ---------------------------------------------------------------------

for column in METRIC_MAPPING:
    if column in comparison_df.columns:
        comparison_df[column] = pd.to_numeric(
            comparison_df[column],
            errors="coerce",
        ).round(2)


# ---------------------------------------------------------------------
# Highlight benchmark
# ---------------------------------------------------------------------


def highlight_benchmark(row):

    if row["Ticker"] == selected_company:
        return ["font-weight: bold" for _ in row]

    return ["" for _ in row]


styled_df = comparison_df.style.apply(
    highlight_benchmark,
    axis=1,
)


st.dataframe(
    styled_df,
    use_container_width=True,
    hide_index=True,
)
