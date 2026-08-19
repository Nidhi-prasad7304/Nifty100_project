"""Portfolio statistics API router."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter

from src.api.database import get_db_connection

router = APIRouter(
    prefix="/portfolio",
    tags=["Portfolio"],
)


# ---------------------------------------------------------------------
# Database helper
# ---------------------------------------------------------------------


def fetch_one(
    connection: sqlite3.Connection,
    query: str,
    params: tuple[Any, ...] = (),
) -> sqlite3.Row | None:
    """Execute query and return one row."""
    return connection.execute(
        query,
        params,
    ).fetchone()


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
# GET /portfolio/stats
# ---------------------------------------------------------------------


@router.get(
    "/stats",
    summary="Get portfolio statistics",
    description=(
        "Return aggregate portfolio statistics including company count, "
        "total market capitalization, average valuation and profitability "
        "metrics, plus sector distribution."
    ),
)
def get_portfolio_stats() -> dict[str, Any]:
    """Return aggregate NIFTY 100 portfolio statistics."""

    connection = get_db_connection()

    try:
        # -------------------------------------------------------------
        # Latest market-cap year
        # -------------------------------------------------------------

        latest_market_cap = fetch_one(
            connection,
            """
            SELECT MAX(year) AS latest_year
            FROM market_cap
            """,
        )

        market_cap_year = (
            latest_market_cap["latest_year"] if latest_market_cap else None
        )

        # -------------------------------------------------------------
        # Latest ratio year
        # -------------------------------------------------------------

        latest_ratio = fetch_one(
            connection,
            """
            SELECT MAX(year) AS latest_year
            FROM financial_ratios
            """,
        )

        ratio_year = latest_ratio["latest_year"] if latest_ratio else None

        # -------------------------------------------------------------
        # Portfolio-level statistics
        # -------------------------------------------------------------

        stats = fetch_one(
            connection,
            """
            SELECT
                COUNT(DISTINCT c.id) AS company_count,

                SUM(mc.market_cap_crore)
                    AS total_market_cap_crore,

                AVG(mc.pe_ratio)
                    AS average_pe,

                AVG(mc.pb_ratio)
                    AS average_pb,

                AVG(mc.ev_ebitda)
                    AS average_ev_ebitda,

                AVG(fr.return_on_equity_pct)
                    AS average_roe,

                AVG(fr.return_on_capital_employed_pct)
                    AS average_roce,

                AVG(fr.debt_to_equity)
                    AS average_debt_to_equity

            FROM companies c

            LEFT JOIN market_cap mc
                ON UPPER(TRIM(mc.company_id))
                   = UPPER(TRIM(c.id))
                AND mc.year = ?

            LEFT JOIN financial_ratios fr
                ON UPPER(TRIM(fr.company_id))
                   = UPPER(TRIM(c.id))
                AND fr.year = ?

            """,
            (
                market_cap_year,
                ratio_year,
            ),
        )

        # -------------------------------------------------------------
        # Sector distribution
        # -------------------------------------------------------------

        sector_distribution = fetch_all(
            connection,
            """
            SELECT
                s.broad_sector AS sector,
                COUNT(DISTINCT s.company_id)
                    AS company_count,
                SUM(mc.market_cap_crore)
                    AS market_cap_crore

            FROM sectors s

            LEFT JOIN market_cap mc
                ON UPPER(TRIM(mc.company_id))
                   = UPPER(TRIM(s.company_id))
                AND mc.year = ?

            GROUP BY s.broad_sector

            ORDER BY
                market_cap_crore DESC,
                s.broad_sector
            """,
            (market_cap_year,),
        )

        # -------------------------------------------------------------
        # Sector weights
        # -------------------------------------------------------------

        total_market_cap = stats["total_market_cap_crore"]

        for sector in sector_distribution:
            sector_market_cap = sector["market_cap_crore"]

            if (
                total_market_cap is not None
                and total_market_cap != 0
                and sector_market_cap is not None
            ):
                sector["portfolio_weight_pct"] = (
                    sector_market_cap / total_market_cap * 100
                )
            else:
                sector["portfolio_weight_pct"] = None

        # -------------------------------------------------------------
        # Response
        # -------------------------------------------------------------

        return {
            "portfolio": {
                "name": "NIFTY 100",
                "company_count": stats["company_count"],
            },
            "data_years": {
                "market_cap_year": market_cap_year,
                "ratio_year": ratio_year,
            },
            "statistics": {
                "total_market_cap_crore": (stats["total_market_cap_crore"]),
                "average_pe": stats["average_pe"],
                "average_pb": stats["average_pb"],
                "average_ev_ebitda": stats["average_ev_ebitda"],
                "average_roe": stats["average_roe"],
                "average_roce": stats["average_roce"],
                "average_debt_to_equity": (stats["average_debt_to_equity"]),
            },
            "sector_distribution": sector_distribution,
        }

    finally:
        connection.close()
