"""
Documents API router.

Endpoint:
    GET /api/v1/companies/{ticker}/documents
"""

from __future__ import annotations

import sqlite3
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException

from src.api.database import get_db_connection

# ---------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------

router = APIRouter(
    prefix="/companies",
    tags=["Documents"],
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
# URL validation helper
# ---------------------------------------------------------------------


def is_valid_url(value: str | None) -> bool:
    """
    Return True when the supplied value is a valid HTTP/HTTPS URL.
    """

    if not value:
        return False

    try:
        parsed = urlparse(value)

        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)

    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------
# GET /companies/{ticker}/documents
# ---------------------------------------------------------------------


@router.get(
    "/{ticker}/documents",
    summary="Get company annual reports",
    description=(
        "Return annual report links for a company with an "
        "is_url_valid flag indicating whether each stored value "
        "has a valid HTTP or HTTPS URL structure."
    ),
)
def get_company_documents(
    ticker: str,
) -> list[dict[str, Any]]:
    """Return annual reports and URL validation status."""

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
        # Fetch documents
        # -------------------------------------------------------------

        documents = fetch_all(
            connection,
            """
            SELECT
                id,
                company_id,
                year,
                annual_report
            FROM documents
            WHERE UPPER(TRIM(company_id)) = ?
            ORDER BY year DESC
            """,
            (ticker,),
        )

        # -------------------------------------------------------------
        # No documents
        # -------------------------------------------------------------

        if not documents:
            raise HTTPException(
                status_code=404,
                detail=(f"No documents found for company '{ticker}'."),
            )

        # -------------------------------------------------------------
        # Add URL validation flag
        # -------------------------------------------------------------

        for document in documents:
            document["is_url_valid"] = is_valid_url(document.get("annual_report"))

        return documents

    finally:
        connection.close()
