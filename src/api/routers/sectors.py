"""Day 40 — Sector API router."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, HTTPException

from src.api.database import get_db_connection

router = APIRouter(
    prefix="/sectors",
    tags=["Sectors"],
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
# GET /api/v1/sectors
# ---------------------------------------------------------------------


@router.get(
    "",
    summary="List all sectors",
)
def list_sectors() -> list[dict[str, Any]]:
    """Return sector-level statistics using true medians."""

    connection = get_db_connection()

    try:
        rows = connection.execute("""
            WITH latest_ratios AS (
                SELECT
                    fr.company_id,
                    fr.return_on_equity_pct,
                    fr.debt_to_equity
                FROM financial_ratios fr
                WHERE fr.year = (
                    SELECT MAX(fr2.year)
                    FROM financial_ratios fr2
                    WHERE UPPER(TRIM(fr2.company_id))
                        = UPPER(TRIM(fr.company_id))
                )
            )

            SELECT
                s.broad_sector,
                s.company_id,
                lr.return_on_equity_pct,
                lr.debt_to_equity

            FROM sectors s

            LEFT JOIN latest_ratios lr
                ON UPPER(TRIM(lr.company_id))
                    = UPPER(TRIM(s.company_id))

            WHERE s.broad_sector IS NOT NULL
              AND TRIM(s.broad_sector) <> ''
            """).fetchall()

        sectors: dict[str, dict[str, Any]] = {}

        for row in rows:
            sector = row["broad_sector"]

            if sector not in sectors:
                sectors[sector] = {
                    "sector": sector,
                    "companies": set(),
                    "roe_values": [],
                    "de_values": [],
                }

            sectors[sector]["companies"].add(row["company_id"])

            if row["return_on_equity_pct"] is not None:
                sectors[sector]["roe_values"].append(row["return_on_equity_pct"])

            if row["debt_to_equity"] is not None:
                sectors[sector]["de_values"].append(row["debt_to_equity"])

        def median(values: list[float]) -> float | None:
            if not values:
                return None

            values = sorted(values)
            n = len(values)

            middle = n // 2

            if n % 2:
                return round(values[middle], 2)

            return round(
                (values[middle - 1] + values[middle]) / 2,
                2,
            )

        result = []

        for sector, data in sorted(sectors.items()):
            result.append(
                {
                    "sector": sector,
                    "company_count": len(data["companies"]),
                    "median_roe": median(data["roe_values"]),
                    "median_pe": None,
                    "median_de": median(data["de_values"]),
                }
            )

        return result

    finally:
        connection.close()


# ---------------------------------------------------------------------
# GET /api/v1/sectors/{sector}/companies
# ---------------------------------------------------------------------


@router.get(
    "/{sector}/companies",
    summary="List companies in a sector",
    description=(
        "Return all companies belonging to a sector "
        "with their latest available financial KPIs."
    ),
)
def get_sector_companies(
    sector: str,
) -> list[dict[str, Any]]:

    sector_aliases = {
        "it": "Information Technology",
    }

    normalized_sector = sector_aliases.get(
        sector.strip().lower(),
        sector.strip(),
    )
    """Return companies belonging to a sector."""

    connection = get_db_connection()

    try:
        # -------------------------------------------------------------
        # Verify sector exists
        # -------------------------------------------------------------

        sector_row = connection.execute(
            """
            SELECT 1
            FROM sectors
            WHERE LOWER(TRIM(broad_sector))
                = LOWER(TRIM(?))
            LIMIT 1
            """,
            (normalized_sector,),
        ).fetchone()

        if sector_row is None:
            raise HTTPException(
                status_code=404,
                detail=f"Sector '{normalized_sector}' not found.",
            )

        # -------------------------------------------------------------
        # Latest KPI for each company
        # -------------------------------------------------------------

        query = """
            WITH latest_ratios AS (
                SELECT
                    fr.*
                FROM financial_ratios fr
                WHERE fr.year = (
                    SELECT MAX(fr2.year)
                    FROM financial_ratios fr2
                    WHERE UPPER(TRIM(fr2.company_id))
                        = UPPER(TRIM(fr.company_id))
                )
            )

            SELECT
                s.company_id,
                c.company_name,

                s.broad_sector,
                s.sub_sector,
                s.market_cap_category,
                s.index_weight_pct,

                lr.year,

                lr.return_on_equity_pct AS roe_pct,
                lr.return_on_capital_employed_pct AS roce_pct,
                lr.debt_to_equity,
                lr.free_cash_flow_cr,
                lr.revenue_cagr_5yr,
                lr.pat_cagr_5yr,
                lr.operating_profit_margin_pct,
                lr.interest_coverage,
                lr.composite_quality_score

            FROM sectors s

            LEFT JOIN companies c
                ON UPPER(TRIM(c.id))
                    = UPPER(TRIM(s.company_id))

            LEFT JOIN latest_ratios lr
                ON UPPER(TRIM(lr.company_id))
                    = UPPER(TRIM(s.company_id))

            WHERE LOWER(TRIM(s.broad_sector))
                = LOWER(TRIM(?))

            ORDER BY
                lr.composite_quality_score DESC,
                s.company_id
        """

        return fetch_all(
            connection,
            query,
            (normalized_sector,),
        )

    finally:
        connection.close()
