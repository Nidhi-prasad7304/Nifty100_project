"""Day 40 — Screener API router."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from src.api.database import get_db_connection

router = APIRouter(
    prefix="/screener",
    tags=["Screener"],
)


# ---------------------------------------------------------------------
# Helpers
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
# GET /api/v1/screener
# ---------------------------------------------------------------------


@router.get(
    "",
    summary="Screen and rank companies",
    description=(
        "Return companies matching optional financial filters. "
        "Results are ranked by composite quality score."
    ),
)
def run_screener(
    min_roe: float | None = Query(
        default=None,
        description="Minimum ROE percentage.",
    ),
    max_de: float | None = Query(
        default=None,
        description="Maximum debt-to-equity ratio.",
    ),
    min_fcf: float | None = Query(
        default=None,
        description="Minimum free cash flow in crore.",
    ),
    sector: str | None = Query(
        default=None,
        description="Broad sector filter.",
    ),
    min_rev_cagr_5yr: float | None = Query(
        default=None,
        description="Minimum 5-year revenue CAGR percentage.",
    ),
    min_pat_cagr_5yr: float | None = Query(
        default=None,
        description="Minimum 5-year PAT CAGR percentage.",
    ),
    max_pe: float | None = Query(
        default=None,
        description="Maximum P/E ratio.",
    ),
) -> list[dict[str, Any]]:
    """
    Screen companies using financial KPI filters.

    Returns:
        One latest financial-ratio record per company,
        ranked by composite quality score.
    """

    # -------------------------------------------------------------
    # Parameter validation
    # -------------------------------------------------------------

    if min_roe is not None and min_roe < 0:
        raise HTTPException(
            status_code=400,
            detail="min_roe cannot be negative.",
        )

    if max_de is not None and max_de < 0:
        raise HTTPException(
            status_code=400,
            detail="max_de cannot be negative.",
        )

    if min_fcf is not None and not isinstance(min_fcf, (int, float)):
        raise HTTPException(
            status_code=400,
            detail="min_fcf must be numeric.",
        )

    if min_rev_cagr_5yr is not None and min_rev_cagr_5yr < -100:
        raise HTTPException(
            status_code=400,
            detail="min_rev_cagr_5yr cannot be less than -100.",
        )

    if min_pat_cagr_5yr is not None and min_pat_cagr_5yr < -100:
        raise HTTPException(
            status_code=400,
            detail="min_pat_cagr_5yr cannot be less than -100.",
        )

    if max_pe is not None and max_pe <= 0:
        raise HTTPException(
            status_code=400,
            detail="max_pe must be greater than zero.",
        )

    connection = get_db_connection()

    try:
        # ---------------------------------------------------------
        # Latest financial-ratio record per company
        # ---------------------------------------------------------
        #
        # financial_ratios currently contains duplicate
        # company/year records. ROW_NUMBER() ensures that the API
        # returns only one latest record per company.
        #
        # year DESC:
        #     latest year first
        #
        # rowid DESC:
        #     deterministic tie-breaker when duplicate
        #     company/year records exist
        #
        query = """
            WITH ranked_ratios AS (
                SELECT
                    fr.*,

                    ROW_NUMBER() OVER (
                        PARTITION BY UPPER(TRIM(fr.company_id))
                        ORDER BY
                            fr.year DESC,
                            fr.rowid DESC
                    ) AS rn

                FROM financial_ratios fr
            )

            SELECT
                rr.company_id,
                c.company_name,

                s.broad_sector,
                s.sub_sector,
                s.market_cap_category,

                rr.year,

                rr.return_on_equity_pct AS roe_pct,
                rr.debt_to_equity,
                rr.free_cash_flow_cr,

                rr.revenue_cagr_5yr,
                rr.pat_cagr_5yr,

                rr.operating_profit_margin_pct,
                rr.interest_coverage,

                rr.composite_quality_score

            FROM ranked_ratios rr

            INNER JOIN companies c
                ON UPPER(TRIM(c.id))
                 = UPPER(TRIM(rr.company_id))

            LEFT JOIN sectors s
                ON UPPER(TRIM(s.company_id))
                 = UPPER(TRIM(rr.company_id))

            WHERE rr.rn = 1
        """

        params: list[Any] = []

        # ---------------------------------------------------------
        # Filters
        # ---------------------------------------------------------

        if min_roe is not None:
            query += """
                AND rr.return_on_equity_pct >= ?
            """
            params.append(min_roe)

        if max_de is not None:
            query += """
                AND (
                    rr.debt_to_equity IS NULL
                    OR rr.debt_to_equity <= ?
                )
            """
            params.append(max_de)

        if min_fcf is not None:
            query += """
                AND rr.free_cash_flow_cr >= ?
            """
            params.append(min_fcf)

        if sector:
            query += """
                AND LOWER(TRIM(s.broad_sector))
                    = LOWER(TRIM(?))
            """
            params.append(sector)

        if min_rev_cagr_5yr is not None:
            query += """
                AND rr.revenue_cagr_5yr >= ?
            """
            params.append(min_rev_cagr_5yr)

        if min_pat_cagr_5yr is not None:
            query += """
                AND rr.pat_cagr_5yr >= ?
            """
            params.append(min_pat_cagr_5yr)

        # ---------------------------------------------------------
        # P/E
        # ---------------------------------------------------------
        #
        # P/E is intentionally not added because the current
        # financial_ratios schema does not contain a P/E column.
        #
        # This filter can be implemented after identifying the
        # existing valuation table/column.
        #

        # ---------------------------------------------------------
        # Ranking
        # ---------------------------------------------------------

        query += """
            ORDER BY
                rr.composite_quality_score DESC,
                rr.return_on_equity_pct DESC,
                rr.revenue_cagr_5yr DESC,
                rr.company_id
        """

        return fetch_all(
            connection,
            query,
            tuple(params),
        )

    finally:
        connection.close()
