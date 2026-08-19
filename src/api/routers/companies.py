"""
Day 39 — Company Data API.

Endpoints:
    GET /api/v1/companies
    GET /api/v1/companies/{ticker}
    GET /api/v1/companies/{ticker}/pl
    GET /api/v1/companies/{ticker}/bs
    GET /api/v1/companies/{ticker}/cashflow
    GET /api/v1/companies/{ticker}/ratios
    GET /api/v1/companies/{ticker}/tearsheet
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from src.api.database import get_db_connection

# ---------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------

router = APIRouter(
    prefix="/companies",
    tags=["Companies"],
)


# ---------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]

TEARSHEET_DIR = PROJECT_ROOT / "output" / "reports" / "tearsheets"


# ---------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------

YEAR_PATTERN = re.compile(r"^\d{4}-\d{2}$")


# ---------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------


def fetch_one(
    connection: sqlite3.Connection,
    query: str,
    params: tuple[Any, ...] = (),
) -> sqlite3.Row | None:
    """Execute a query and return one row."""
    return connection.execute(query, params).fetchone()


def fetch_all(
    connection: sqlite3.Connection,
    query: str,
    params: tuple[Any, ...] = (),
) -> list[dict[str, Any]]:
    """Execute a query and return all rows as dictionaries."""
    rows = connection.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def get_company(
    connection: sqlite3.Connection,
    ticker: str,
) -> sqlite3.Row | None:
    """Return a company row by NSE ticker."""
    return fetch_one(
        connection,
        """
        SELECT *
        FROM companies
        WHERE UPPER(TRIM(id)) = ?
        """,
        (ticker.strip().upper(),),
    )


def get_sector_data(
    connection: sqlite3.Connection,
    ticker: str,
) -> sqlite3.Row | None:
    """Return sector mapping for a company."""
    return fetch_one(
        connection,
        """
        SELECT *
        FROM sectors
        WHERE UPPER(TRIM(company_id)) = ?
        """,
        (ticker.strip().upper(),),
    )


# ---------------------------------------------------------------------
# Year validation
# ---------------------------------------------------------------------


def validate_year_parameter(
    value: str | None,
    parameter_name: str,
) -> str | None:
    """
    Validate YYYY-MM query parameters.

    Returns the original value when valid.
    """
    if value is None:
        return None

    if not YEAR_PATTERN.fullmatch(value):
        raise HTTPException(
            status_code=400,
            detail=(f"{parameter_name} must use YYYY-MM format. Received: {value}"),
        )

    month = int(value[5:7])

    if month < 1 or month > 12:
        raise HTTPException(
            status_code=400,
            detail=(f"{parameter_name} must contain a valid month between 01 and 12."),
        )

    return value


def validate_year_range(
    from_year: str | None,
    to_year: str | None,
) -> tuple[str | None, str | None]:
    """Validate and compare optional year range parameters."""

    from_year = validate_year_parameter(
        from_year,
        "from_year",
    )

    to_year = validate_year_parameter(
        to_year,
        "to_year",
    )

    if from_year and to_year and from_year > to_year:
        raise HTTPException(
            status_code=400,
            detail="from_year cannot be greater than to_year.",
        )

    return from_year, to_year


# ---------------------------------------------------------------------
# Company existence helper
# ---------------------------------------------------------------------


def require_company(
    connection: sqlite3.Connection,
    ticker: str,
) -> sqlite3.Row:
    """Return company or raise HTTP 404."""
    company = get_company(connection, ticker)

    if company is None:
        raise HTTPException(
            status_code=404,
            detail=f"Company '{ticker.upper()}' not found.",
        )

    return company


# ---------------------------------------------------------------------
# GET /companies
# ---------------------------------------------------------------------


@router.get(
    "",
    summary="List all companies",
    description=(
        "Return the NIFTY 100 company universe with latest ROE and ROCE "
        "plus optional sector, market-cap, and search filters."
    ),
)
def list_companies(
    sector: str | None = Query(
        default=None,
        description="Filter by broad sector.",
    ),
    market_cap_category: str | None = Query(
        default=None,
        description="Filter by market-cap category.",
    ),
    search: str | None = Query(
        default=None,
        description="Partial company name or ticker search.",
    ),
) -> list[dict[str, Any]]:
    """Return company universe with latest KPI values."""

    connection = get_db_connection()

    try:
        query = """
            WITH latest_ratios AS (
                SELECT
                    fr.company_id,
                    fr.return_on_equity_pct,
                    fr.return_on_capital_employed_pct,
                    ROW_NUMBER() OVER (
                        PARTITION BY UPPER(TRIM(fr.company_id))
                        ORDER BY fr.year DESC
                    ) AS rn
                FROM financial_ratios fr
            )

            SELECT
                c.id,
                c.id AS company_id,
                c.company_name AS company_name,
                s.broad_sector,
                s.sub_sector,
                s.market_cap_category,

                lr.return_on_equity_pct AS roe_pct,
                lr.return_on_capital_employed_pct AS roce_pct

            FROM companies c

            LEFT JOIN sectors s
                ON UPPER(TRIM(s.company_id))
                    = UPPER(TRIM(c.id))

            LEFT JOIN latest_ratios lr
                ON UPPER(TRIM(lr.company_id))
                    = UPPER(TRIM(c.id))
                AND lr.rn = 1

            WHERE 1 = 1
        """

        params: list[Any] = []

        if sector:
            query += """
                AND LOWER(TRIM(s.broad_sector)) = LOWER(TRIM(?))
            """
            params.append(sector)

        if market_cap_category:
            query += """
                AND LOWER(TRIM(s.market_cap_category))
                    = LOWER(TRIM(?))
            """
            params.append(market_cap_category)

        if search:
            query += """
            AND (
                LOWER(c.id) LIKE LOWER(?)
                OR LOWER(c.company_name) LIKE LOWER(?)
            )
            """

            search_pattern = f"%{search.strip()}%"

            params.extend(
                [
                    search_pattern,
                    search_pattern,
                ]
            )

        query += """
            ORDER BY c.id
        """

        return fetch_all(
            connection,
            query,
            tuple(params),
        )

    finally:
        connection.close()


# ---------------------------------------------------------------------
# GET /companies/{ticker}
# ---------------------------------------------------------------------


@router.get(
    "/{ticker}",
    summary="Get company profile",
    description=(
        "Return full company information, latest-year KPIs, and sector information."
    ),
)
def get_company_profile(
    ticker: str,
    year: str | None = Query(
        default=None,
        description="Optional year in YYYY-MM format.",
    ),
) -> dict[str, Any]:
    """Return complete company profile."""

    connection = get_db_connection()

    try:
        company = require_company(
            connection,
            ticker,
        )

        company_id = company["id"]

        if year is not None:
            validate_year_parameter(
                year,
                "year",
            )

        # -------------------------------------------------------------
        # Determine KPI year
        # -------------------------------------------------------------

        if year:
            kpi_year = year
        else:
            latest_row = fetch_one(
                connection,
                """
                SELECT MAX(year) AS latest_year
                FROM financial_ratios
                WHERE company_id = ?
                """,
                (company_id,),
            )

            kpi_year = latest_row["latest_year"] if latest_row else None

        # -------------------------------------------------------------
        # Latest / requested KPI data
        # -------------------------------------------------------------

        latest_kpis: dict[str, Any] = {}

        if kpi_year is not None:
            ratio_row = fetch_one(
                connection,
                """
                SELECT *
                FROM financial_ratios
                WHERE company_id = ?
                  AND year = ?
                LIMIT 1
                """,
                (
                    company_id,
                    kpi_year,
                ),
            )

            if ratio_row:
                latest_kpis = dict(ratio_row)

        # -------------------------------------------------------------
        # Sector data
        # -------------------------------------------------------------

        sector_row = get_sector_data(
            connection,
            company_id,
        )

        sector_data = dict(sector_row) if sector_row else {}

        return {
            "company": dict(company),
            "latest_kpis": latest_kpis,
            "sector": sector_data,
        }

    finally:
        connection.close()


# ---------------------------------------------------------------------
# Generic financial-history helper
# ---------------------------------------------------------------------


def get_history(
    ticker: str,
    table_name: str,
    from_year: str | None,
    to_year: str | None,
) -> list[dict[str, Any]]:
    """
    Return historical rows from a financial table.

    The database has historically used both integer-like years and
    YYYY-MM-compatible year values, so filtering is performed against
    the first seven characters after converting the value to text.
    """

    from_year, to_year = validate_year_range(
        from_year,
        to_year,
    )

    connection = get_db_connection()

    try:
        company = require_company(
            connection,
            ticker,
        )

        company_id = company["id"]

        query = f"""
            SELECT *
            FROM "{table_name}"
            WHERE company_id = ?
        """

        params: list[Any] = [
            company_id,
        ]

        if from_year:
            query += """
                AND substr(CAST(year AS TEXT), 1, 7) >= ?
            """
            params.append(from_year)

        if to_year:
            query += """
                AND substr(CAST(year AS TEXT), 1, 7) <= ?
            """
            params.append(to_year)

        query += """
            ORDER BY year
        """

        return fetch_all(
            connection,
            query,
            tuple(params),
        )

    finally:
        connection.close()


# ---------------------------------------------------------------------
# GET /companies/{ticker}/pl
# ---------------------------------------------------------------------


@router.get(
    "/{ticker}/pl",
    summary="Get P&L history",
)
def get_company_pl(
    ticker: str,
    from_year: str | None = Query(
        default=None,
        description="Start year in YYYY-MM format.",
    ),
    to_year: str | None = Query(
        default=None,
        description="End year in YYYY-MM format.",
    ),
) -> list[dict[str, Any]]:
    """Return company profit-and-loss history."""

    return get_history(
        ticker=ticker,
        table_name="profitandloss",
        from_year=from_year,
        to_year=to_year,
    )


# ---------------------------------------------------------------------
# GET /companies/{ticker}/bs
# ---------------------------------------------------------------------


@router.get(
    "/{ticker}/bs",
    summary="Get balance sheet history",
)
def get_company_balance_sheet(
    ticker: str,
    from_year: str | None = Query(
        default=None,
        description="Start year in YYYY-MM format.",
    ),
    to_year: str | None = Query(
        default=None,
        description="End year in YYYY-MM format.",
    ),
) -> list[dict[str, Any]]:
    """Return company balance-sheet history."""

    return get_history(
        ticker=ticker,
        table_name="balancesheet",
        from_year=from_year,
        to_year=to_year,
    )


# ---------------------------------------------------------------------
# GET /companies/{ticker}/cashflow
# ---------------------------------------------------------------------


@router.get(
    "/{ticker}/cashflow",
    summary="Get cash flow history",
)
def get_company_cashflow(
    ticker: str,
    from_year: str | None = Query(
        default=None,
        description="Start year in YYYY-MM format.",
    ),
    to_year: str | None = Query(
        default=None,
        description="End year in YYYY-MM format.",
    ),
) -> list[dict[str, Any]]:
    """Return company cash-flow history."""

    return get_history(
        ticker=ticker,
        table_name="cashflow",
        from_year=from_year,
        to_year=to_year,
    )


# ---------------------------------------------------------------------
# GET /companies/{ticker}/ratios
# ---------------------------------------------------------------------


@router.get(
    "/{ticker}/ratios",
    summary="Get company financial ratios",
)
def get_company_ratios(
    ticker: str,
    year: str | None = Query(
        default=None,
        description=(
            "Optional year in YYYY-MM format. "
            "If omitted, all available years are returned."
        ),
    ),
) -> list[dict[str, Any]]:
    """Return computed financial KPIs for a company."""

    if year is not None:
        validate_year_parameter(
            year,
            "year",
        )

    connection = get_db_connection()

    try:
        company = require_company(
            connection,
            ticker,
        )

        query = """
            SELECT *
            FROM financial_ratios
            WHERE company_id = ?
        """

        params: list[Any] = [
            company["id"],
        ]

        if year:
            query += """
                AND substr(CAST(year AS TEXT), 1, 7) = ?
            """
            params.append(year)

        query += """
            ORDER BY year
        """

        return fetch_all(
            connection,
            query,
            tuple(params),
        )

    finally:
        connection.close()


@router.get(
    "/{ticker}/peers/compare",
    summary="Compare company with peers",
    description=(
        "Return radar comparison data containing 8 metrics "
        "for the company, peer-group average, and benchmark company."
    ),
)
def compare_company_with_peers(
    ticker: str,
) -> dict[str, Any]:
    """
    Compare a company against its peer group.

    Returns 8 radar-axis metrics for:
        1. Selected company
        2. Peer-group average
        3. Benchmark company

    The benchmark company is selected as the company with the
    highest average percentile rank across the 10 peer metrics.
    """

    ticker = ticker.strip().upper()

    connection = get_db_connection()

    try:
        # -------------------------------------------------------------
        # 1. Validate company
        # -------------------------------------------------------------

        company = require_company(
            connection,
            ticker,
        )

        company_id = company["id"]

        # -------------------------------------------------------------
        # 2. Find the company's peer group
        # -------------------------------------------------------------

        peer_group_row = fetch_one(
            connection,
            """
            SELECT peer_group_name
            FROM peer_percentiles
            WHERE UPPER(TRIM(company_id)) = ?
            LIMIT 1
            """,
            (company_id.upper(),),
        )

        if peer_group_row is None:
            raise HTTPException(
                status_code=404,
                detail=(f"No peer group found for company '{ticker}'."),
            )

        peer_group = peer_group_row["peer_group_name"]

        # -------------------------------------------------------------
        # 3. Define the 8 radar metrics
        # -------------------------------------------------------------

        radar_metrics = [
            "ROE",
            "ROCE",
            "Revenue CAGR 5yr",
            "PAT CAGR 5yr",
            "EPS CAGR 5yr",
            "FCF",
            "Net Profit Margin",
            "D/E",
        ]

        # -------------------------------------------------------------
        # 4. Fetch all peer data
        # -------------------------------------------------------------

        rows = fetch_all(
            connection,
            """
            SELECT
                pp.company_id,
                c.company_name,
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

            ORDER BY pp.company_id, pp.metric
            """,
            (peer_group,),
        )

        if not rows:
            raise HTTPException(
                status_code=404,
                detail=(f"No peer data found for peer group '{peer_group}'."),
            )

        # -------------------------------------------------------------
        # 5. Group rows company-wise
        # -------------------------------------------------------------

        peer_companies: dict[str, dict[str, Any]] = {}

        for row in rows:
            peer_company_id = row["company_id"]

            if peer_company_id not in peer_companies:
                peer_companies[peer_company_id] = {
                    "company_id": peer_company_id,
                    "company_name": row["company_name"],
                    "year": row["year"],
                    "metrics": {},
                    "percentiles": [],
                }

            metric = row["metric"]

            peer_companies[peer_company_id]["metrics"][metric] = row["value"]

            if row["percentile_rank"] is not None:
                peer_companies[peer_company_id]["percentiles"].append(
                    row["percentile_rank"]
                )

        # -------------------------------------------------------------
        # 6. Make sure requested company exists in peer group
        # -------------------------------------------------------------

        if company_id not in peer_companies:
            raise HTTPException(
                status_code=404,
                detail=(f"Company '{ticker}' does not have peer comparison data."),
            )

        # -------------------------------------------------------------
        # 7. Calculate peer-group average
        # -------------------------------------------------------------

        peer_average: dict[str, float | None] = {}

        for metric in radar_metrics:
            values = []

            for peer_company in peer_companies.values():
                value = peer_company["metrics"].get(metric)

                if value is not None:
                    values.append(float(value))

            if values:
                peer_average[metric] = round(
                    sum(values) / len(values),
                    2,
                )
            else:
                peer_average[metric] = None

        # -------------------------------------------------------------
        # 8. Select benchmark company
        # -------------------------------------------------------------

        benchmark_company = None
        benchmark_score = None

        for peer_company in peer_companies.values():
            percentiles = peer_company["percentiles"]

            if not percentiles:
                continue

            average_percentile = sum(percentiles) / len(percentiles)

            if benchmark_score is None or average_percentile > benchmark_score:
                benchmark_score = average_percentile
                benchmark_company = peer_company

        if benchmark_company is None:
            raise HTTPException(
                status_code=404,
                detail=(
                    f"Unable to determine benchmark company "
                    f"for peer group '{peer_group}'."
                ),
            )

        # -------------------------------------------------------------
        # 9. Build selected-company radar data
        # -------------------------------------------------------------

        selected_company = peer_companies[company_id]

        company_values = {
            metric: selected_company["metrics"].get(metric) for metric in radar_metrics
        }

        benchmark_values = {
            metric: benchmark_company["metrics"].get(metric) for metric in radar_metrics
        }

        # -------------------------------------------------------------
        # 10. Return radar comparison
        # -------------------------------------------------------------

        return {
            "company": {
                "company_id": company_id,
                "company_name": company["company_name"],
                "peer_group": peer_group,
                "year": selected_company["year"],
            },
            "benchmark": {
                "company_id": benchmark_company["company_id"],
                "company_name": benchmark_company["company_name"],
                "average_percentile_rank": round(
                    benchmark_score * 100,
                    2,
                ),
            },
            "metrics": radar_metrics,
            "radar": {
                "company": company_values,
                "peer_average": peer_average,
                "benchmark": benchmark_values,
            },
        }

    finally:
        connection.close()


# ---------------------------------------------------------------------
# GET /companies/{ticker}/tearsheet
# ---------------------------------------------------------------------


@router.get(
    "/{ticker}/tearsheet",
    summary="Download company tearsheet",
    responses={
        200: {
            "description": "Company tearsheet PDF.",
            "content": {"application/pdf": {}},
        },
        404: {
            "description": "Company or tearsheet not found.",
        },
    },
)
def get_company_tearsheet(
    ticker: str,
) -> FileResponse:
    """Return the pre-generated company tearsheet PDF."""

    ticker = ticker.strip().upper()

    connection = get_db_connection()

    try:
        require_company(
            connection,
            ticker,
        )
    finally:
        connection.close()

    tearsheet_path = TEARSHEET_DIR / f"{ticker}_tearsheet.pdf"

    if not tearsheet_path.exists():
        raise HTTPException(
            status_code=404,
            detail=(f"Tearsheet for company '{ticker}' was not found."),
        )

    return FileResponse(
        path=tearsheet_path,
        media_type="application/pdf",
        filename=tearsheet_path.name,
    )
