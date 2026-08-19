"""
Valuation API router.

Endpoints:
    GET /api/v1/market-cap/{ticker}
"""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, HTTPException

from src.api.database import get_db_connection

# ---------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------

router = APIRouter(
    prefix="",
    tags=["Valuation"],
)


# ---------------------------------------------------------------------
# Database helper
# ---------------------------------------------------------------------


def fetch_all(
    connection: sqlite3.Connection,
    query: str,
    params: tuple[Any, ...] = (),
) -> list[dict[str, Any]]:
    """Execute query and return rows as dictionaries."""

    rows = connection.execute(
        query,
        params,
    ).fetchall()

    return [dict(row) for row in rows]


# ---------------------------------------------------------------------
# GET /api/v1/market-cap/{ticker}
# ---------------------------------------------------------------------


@router.get(
    "/market-cap/{ticker}",
    summary="Get market-cap and valuation data",
    description=(
        "Return historical market capitalization and valuation "
        "metrics for a company, including market cap, enterprise "
        "value, P/E, P/B, EV/EBITDA, and dividend yield."
    ),
)
def get_market_cap(
    ticker: str,
) -> list[dict[str, Any]]:
    """Return market-cap and valuation history for a company."""

    ticker = ticker.strip().upper()

    connection = get_db_connection()

    try:
        # -------------------------------------------------------------
        # Check company exists
        # -------------------------------------------------------------

        company = connection.execute(
            """
            SELECT
                id,
                company_name
            FROM companies
            WHERE UPPER(TRIM(id)) = ?
            LIMIT 1
            """,
            (ticker,),
        ).fetchone()

        if company is None:
            raise HTTPException(
                status_code=404,
                detail=f"Company '{ticker}' not found.",
            )

        # -------------------------------------------------------------
        # Fetch market-cap data
        # -------------------------------------------------------------

        rows = fetch_all(
            connection,
            """
            SELECT
                company_id,
                year,
                market_cap_crore,
                enterprise_value_crore,
                pe_ratio,
                pb_ratio,
                ev_ebitda,
                dividend_yield_pct
            FROM market_cap
            WHERE UPPER(TRIM(company_id)) = ?
            ORDER BY year
            """,
            (ticker,),
        )

        # -------------------------------------------------------------
        # No data
        # -------------------------------------------------------------

        if not rows:
            raise HTTPException(
                status_code=404,
                detail=(f"No market-cap data found for company '{ticker}'."),
            )

        return rows

    finally:
        connection.close()
