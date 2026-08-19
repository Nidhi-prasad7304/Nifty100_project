import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

# ---------------------------------------------------------------------
# Database configuration
# ---------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[3]
DB_PATH = BASE_DIR / "data" / "db" / "nifty100.db"


def get_connection():
    """Create a connection to the Nifty 100 SQLite database."""
    return sqlite3.connect(DB_PATH)


# ---------------------------------------------------------------------
# Companies
# ---------------------------------------------------------------------


@st.cache_data(ttl=600)
def get_companies():
    """
    Return all companies with their sector information.
    """
    conn = get_connection()

    try:
        query = """
            SELECT
                c.id AS company_id,
                c.company_name,
                c.company_logo,
                c.about_company,
                c.website,
                c.nse_profile,
                c.bse_profile,
                c.face_value,
                c.book_value,
                s.broad_sector,
                s.sub_sector,
                s.index_weight_pct,
                s.market_cap_category
            FROM companies c
            LEFT JOIN sectors s
                ON c.id = s.company_id
            ORDER BY c.company_name
        """

        return pd.read_sql_query(query, conn)

    finally:
        conn.close()


# ---------------------------------------------------------------------
# Financial Ratios
# ---------------------------------------------------------------------


@st.cache_data(ttl=600)
def get_ratios(ticker, year=None):
    """
    Return financial ratios for a company.

    Parameters
    ----------
    ticker : str
        NSE/company ticker.
    year : optional
        Financial year to filter.
        If None, all available years are returned.
    """
    conn = get_connection()

    try:
        query = """
            SELECT
                fr.*,
                c.company_name,
                s.broad_sector,
                s.sub_sector
            FROM financial_ratios fr

            LEFT JOIN companies c
                ON fr.company_id = c.id

            LEFT JOIN sectors s
                ON fr.company_id = s.company_id

            WHERE fr.company_id = ?
        """

        params = [ticker]

        if year is not None:
            query += """
                AND fr.year = ?
            """
            params.append(str(year))

        query += """
            ORDER BY CAST(substr(fr.year, -4) AS INTEGER)
        """

        return pd.read_sql_query(query, conn, params=params)

    finally:
        conn.close()


# ---------------------------------------------------------------------
# Profit & Loss
# ---------------------------------------------------------------------


@st.cache_data(ttl=600)
def get_pl(ticker):
    """
    Return Profit & Loss history for a company.
    """
    conn = get_connection()

    try:
        query = """
            SELECT
                pl.*,
                c.company_name
            FROM profitandloss pl

            LEFT JOIN companies c
                ON pl.company_id = c.id

            WHERE pl.company_id = ?

            ORDER BY CAST(substr(pl.year, -4) AS INTEGER)
        """

        return pd.read_sql_query(query, conn, params=[ticker])

    finally:
        conn.close()


# ---------------------------------------------------------------------
# Balance Sheet
# ---------------------------------------------------------------------


@st.cache_data(ttl=600)
def get_bs(ticker):
    """
    Return Balance Sheet history for a company.
    """
    conn = get_connection()

    try:
        query = """
            SELECT
                bs.*,
                c.company_name
            FROM balancesheet bs

            LEFT JOIN companies c
                ON bs.company_id = c.id

            WHERE bs.company_id = ?

            ORDER BY CAST(substr(bs.year, -4) AS INTEGER)
        """

        return pd.read_sql_query(query, conn, params=[ticker])

    finally:
        conn.close()


# ---------------------------------------------------------------------
# Cash Flow
# ---------------------------------------------------------------------


@st.cache_data(ttl=600)
def get_cf(ticker):
    """
    Return Cash Flow history and FCF-related KPIs.
    """
    conn = get_connection()

    try:
        query = """
            SELECT
                cf.*,

                ck.fcf,
                ck.cfo_quality_score,
                ck.cfo_quality_label,
                ck.capex_intensity,
                ck.capex_label,
                ck.fcf_conversion_rate,

                c.company_name

            FROM cashflow cf

            LEFT JOIN cashflow_kpis ck
                ON cf.company_id = ck.company_id
                AND CAST(substr(cf.year, -4) AS INTEGER) = ck.year

            LEFT JOIN companies c
                ON cf.company_id = c.id

            WHERE cf.company_id = ?

            ORDER BY CAST(substr(cf.year, -4) AS INTEGER)
        """

        return pd.read_sql_query(query, conn, params=[ticker])

    finally:
        conn.close()


# ---------------------------------------------------------------------
# Sectors
# ---------------------------------------------------------------------


@st.cache_data(ttl=600)
def get_sectors():
    """
    Return sector information for all companies.
    """
    conn = get_connection()

    try:
        query = """
            SELECT
                s.company_id,
                c.company_name,
                s.broad_sector,
                s.sub_sector,
                s.index_weight_pct,
                s.market_cap_category
            FROM sectors s

            LEFT JOIN companies c
                ON s.company_id = c.id

            ORDER BY
                s.broad_sector,
                c.company_name
        """

        return pd.read_sql_query(query, conn)

    finally:
        conn.close()


# ---------------------------------------------------------------------
# Peer Percentiles
# ---------------------------------------------------------------------


@st.cache_data(ttl=600)
def get_peers(group_name):
    """
    Return peer percentile data for a selected peer group.

    Parameters
    ----------
    group_name : str
        Peer group name.
    """
    conn = get_connection()

    try:
        query = """
            SELECT
                pp.company_id,
                c.company_name,
                pp.peer_group_name,
                pp.metric,
                pp.value,
                pp.percentile_rank,
                pp.year,
                s.broad_sector,
                s.sub_sector

            FROM peer_percentiles pp

            LEFT JOIN companies c
                ON pp.company_id = c.id

            LEFT JOIN sectors s
                ON pp.company_id = s.company_id

            WHERE pp.peer_group_name = ?

            ORDER BY
                c.company_name,
                pp.metric
        """

        return pd.read_sql_query(query, conn, params=[group_name])

    finally:
        conn.close()


# ---------------------------------------------------------------------
# Valuation
# ---------------------------------------------------------------------


@st.cache_data(ttl=600)
def get_valuation(ticker):
    """
    Return the latest valuation information for a company.

    Combines market_cap and financial_ratios data.
    """
    conn = get_connection()

    try:
        query = """
            WITH latest_market AS (
                SELECT
                    mc.*,
                    ROW_NUMBER() OVER (
                        PARTITION BY mc.company_id
                        ORDER BY CAST(substr(mc.year, -4) AS INTEGER) DESC
                    ) AS rn
                FROM market_cap mc
                WHERE mc.company_id = ?
            ),

            latest_ratios AS (
                SELECT
                    fr.*,
                    ROW_NUMBER() OVER (
                        PARTITION BY fr.company_id
                        ORDER BY CAST(substr(fr.year, -4) AS INTEGER) DESC
                    ) AS rn
                FROM financial_ratios fr
                WHERE fr.company_id = ?
            )

            SELECT
                c.id AS company_id,
                c.company_name,

                s.broad_sector,
                s.sub_sector,

                mc.year,

                mc.market_cap_crore,
                mc.enterprise_value_crore,
                mc.pe_ratio,
                mc.pb_ratio,
                mc.ev_ebitda,
                mc.dividend_yield_pct,

                fr.free_cash_flow_cr,
                fr.composite_quality_score,
                fr.return_on_equity_pct,
                fr.return_on_capital_employed_pct,
                fr.revenue_cagr_5yr,
                fr.pat_cagr_5yr,

                CASE
                    WHEN mc.market_cap_crore IS NOT NULL
                         AND mc.market_cap_crore != 0
                    THEN
                        (fr.free_cash_flow_cr / mc.market_cap_crore) * 100
                    ELSE NULL
                END AS fcf_yield_pct

            FROM latest_market mc

            LEFT JOIN latest_ratios fr
                ON mc.company_id = fr.company_id
                AND fr.rn = 1

            LEFT JOIN companies c
                ON mc.company_id = c.id

            LEFT JOIN sectors s
                ON mc.company_id = s.company_id

            WHERE mc.rn = 1
        """

        return pd.read_sql_query(query, conn, params=[ticker, ticker])

    finally:
        conn.close()


@st.cache_data(ttl=600)
def get_home_data(year=2024):
    conn = sqlite3.connect(DB_PATH)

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

        latest_market_cap AS (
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
            fr.broad_sector,
            fr.return_on_equity_pct,
            fr.debt_to_equity,
            fr.revenue_cagr_5yr,
            fr.composite_quality_score,
            mc.pe_ratio,
            mc.pb_ratio,
            mc.dividend_yield_pct

        FROM latest_ratios fr

        LEFT JOIN companies c
            ON fr.company_id = c.id

        LEFT JOIN latest_market_cap mc
            ON fr.company_id = mc.company_id
            AND fr.year = mc.year
            AND mc.rn = 1

        WHERE fr.rn = 1

        ORDER BY fr.company_id
    """

    df = pd.read_sql_query(query, conn, params=[str(year), str(year)])

    conn.close()

    return df


# ---------------------------------------------------------------------
# Screener Data
# ---------------------------------------------------------------------


@st.cache_data(ttl=600)
def get_screener_data(year=2024):
    """
    Return latest financial and valuation metrics for the screener.
    One row per company for the selected year.
    """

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

                fr.return_on_equity_pct,
                fr.debt_to_equity,
                fr.free_cash_flow_cr,
                fr.revenue_cagr_5yr,
                fr.pat_cagr_5yr,
                fr.operating_profit_margin_pct,
                fr.interest_coverage AS interest_coverage,
                fr.composite_quality_score,

                mc.pe_ratio,
                mc.pb_ratio,
                mc.dividend_yield_pct

            FROM latest_ratios fr

            LEFT JOIN companies c
                ON fr.company_id = c.id

            LEFT JOIN sectors s
                ON fr.company_id = s.company_id

            LEFT JOIN latest_market mc
                ON fr.company_id = mc.company_id
                AND fr.year = mc.year
                AND mc.rn = 1

            WHERE fr.rn = 1

            ORDER BY fr.company_id
        """

        return pd.read_sql_query(query, conn, params=[str(year), str(year)])

    finally:
        conn.close()
