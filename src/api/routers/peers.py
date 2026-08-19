"""Peer comparison API router."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, HTTPException

from src.api.database import get_db_connection

router = APIRouter(
    prefix="/peers",
    tags=["Peers"],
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
# GET /peers/{group_name}
# ---------------------------------------------------------------------


@router.get(
    "/{group_name}",
    summary="Get peer group companies",
    description=(
        "Return all companies in a peer group with percentile ranks "
        "for the 10 peer metrics."
    ),
)
def get_peer_group(
    group_name: str,
) -> list[dict[str, Any]]:
    """Return companies belonging to a peer group."""

    connection = get_db_connection()

    try:
        # -------------------------------------------------------------
        # Check whether peer group exists
        # -------------------------------------------------------------

        group_row = connection.execute(
            """
            SELECT 1
            FROM peer_percentiles
            WHERE LOWER(TRIM(peer_group_name))
                  = LOWER(TRIM(?))
            LIMIT 1
            """,
            (group_name,),
        ).fetchone()

        if group_row is None:
            raise HTTPException(
                status_code=404,
                detail=f"Peer group '{group_name}' not found.",
            )

        # -------------------------------------------------------------
        # Fetch peer percentile data
        # -------------------------------------------------------------

        rows = fetch_all(
            connection,
            """
            SELECT
                pp.company_id,
                c.company_name,
                pp.peer_group_name,
                pp.metric,
                pp.value,
                pp.percentile_rank,
                pp.year

            FROM peer_percentiles pp

            LEFT JOIN companies c
                ON UPPER(TRIM(c.id))
                   = UPPER(TRIM(pp.company_id))

            WHERE LOWER(TRIM(pp.peer_group_name))
                  = LOWER(TRIM(?))

            ORDER BY
                pp.company_id,
                pp.metric
            """,
            (group_name,),
        )

        # -------------------------------------------------------------
        # Convert long format into company-level records
        # -------------------------------------------------------------

        companies: dict[str, dict[str, Any]] = {}

        for row in rows:
            company_id = row["company_id"]

            if company_id not in companies:
                companies[company_id] = {
                    "company_id": company_id,
                    "company_name": row["company_name"],
                    "peer_group": row["peer_group_name"],
                    "year": row["year"],
                    "metrics": {},
                }

            metric = row["metric"]

            companies[company_id]["metrics"][metric] = {
                "value": row["value"],
                "percentile_rank": row["percentile_rank"],
            }

        return list(companies.values())

    finally:
        connection.close()
