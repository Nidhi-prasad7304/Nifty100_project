import sqlite3
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

# ---------------------------------------------------------------------
# Project path
# ---------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]

if str(PROJECT_ROOT) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(PROJECT_ROOT))


from src.dashboard.utils.db import get_companies

# ---------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------

st.title("Annual Reports")

st.caption("Browse annual reports of Nifty 100 companies by financial year.")


# ---------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------

DB_PATH = PROJECT_ROOT / "data" / "db" / "nifty100.db"


def get_connection():
    return sqlite3.connect(DB_PATH)


# ---------------------------------------------------------------------
# Load annual reports
# ---------------------------------------------------------------------


@st.cache_data(ttl=600)
def get_annual_reports(company_id):
    conn = get_connection()

    try:
        query = """
            SELECT
                company_id,
                year,
                annual_report
            FROM documents
            WHERE company_id = ?
            ORDER BY CAST(substr(year, -4) AS INTEGER) DESC
        """

        return pd.read_sql_query(query, conn, params=[company_id])

    finally:
        conn.close()


# ---------------------------------------------------------------------
# Check report URL
# ---------------------------------------------------------------------


@st.cache_data(ttl=3600)
def check_report_url(url):
    """
    Check whether an annual report URL is reachable.

    Returns:
        True  -> report available
        False -> unavailable / 404 / invalid URL
    """

    if not url or pd.isna(url):
        return False

    try:
        response = requests.head(
            url, allow_redirects=True, timeout=8, headers={"User-Agent": "Mozilla/5.0"}
        )

        # Some BSE servers do not properly support HEAD.
        # Fall back to GET when necessary.
        if response.status_code in (403, 405):
            response = requests.get(
                url,
                allow_redirects=True,
                timeout=8,
                headers={"User-Agent": "Mozilla/5.0"},
                stream=True,
            )

        return response.status_code < 400

    except requests.RequestException:
        return False


# ---------------------------------------------------------------------
# Company selection
# ---------------------------------------------------------------------

companies = get_companies()

if companies.empty:
    st.error("No company data available.")
    st.stop()


company_options = companies[["company_id", "company_name"]].drop_duplicates()

company_options = company_options.sort_values("company_name").reset_index(drop=True)


st.subheader("Select Company")

selected_company_name = st.selectbox(
    "Search Company", company_options["company_name"].tolist()
)


selected_company = company_options[
    company_options["company_name"] == selected_company_name
].iloc[0]

company_id = selected_company["company_id"]


# ---------------------------------------------------------------------
# Company information
# ---------------------------------------------------------------------

company_info = companies[companies["company_id"] == company_id].iloc[0]


st.markdown("---")

st.subheader(company_info["company_name"])

if pd.notna(company_info.get("broad_sector")):
    st.caption(
        f"{company_info['broad_sector']}"
        + (
            f" • {company_info['sub_sector']}"
            if pd.notna(company_info.get("sub_sector"))
            else ""
        )
    )


# ---------------------------------------------------------------------
# Annual reports
# ---------------------------------------------------------------------

reports = get_annual_reports(company_id)


if reports.empty:
    st.warning("No annual reports are available for this company.")
    st.stop()


st.markdown("### Available Annual Reports")


# ---------------------------------------------------------------------
# Report list
# ---------------------------------------------------------------------

for _, report in reports.iterrows():
    year = report["year"]
    url = report["annual_report"]

    # Extract a clean year for display
    display_year = str(year)

    if pd.isna(url) or not str(url).strip():
        col1, col2 = st.columns([2, 4])

        with col1:
            st.markdown(f"**{display_year}**")

        with col2:
            st.markdown(
                '<span style="color:red; font-weight:600;">Report unavailable</span>',
                unsafe_allow_html=True,
            )

        continue

    url = str(url).strip()

    available = check_report_url(url)

    col1, col2 = st.columns([2, 4])

    with col1:
        st.markdown(f"**{display_year}**")

    with col2:
        if available:
            st.markdown(f"[📄 View Annual Report]({url})")

        else:
            st.markdown(
                '<span style="color:red; font-weight:600;">Report unavailable</span>',
                unsafe_allow_html=True,
            )
