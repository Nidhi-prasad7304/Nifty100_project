"""
Day 38 — FastAPI Server Scaffold.

Creates the FastAPI application, SQLite connection,
CORS middleware, request logging middleware, API routers,
and health endpoint.
"""

from __future__ import annotations

import logging
import sqlite3
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from src.api.database import get_db_connection
from src.api.routers import (
    companies,
    documents,
    health,
    peers,
    portfolio,
    screener,
    sectors,
    valuation,
)

# ---------------------------------------------------------------------
# Project configuration
# ---------------------------------------------------------------------

API_PREFIX = "/api/v1"
API_VERSION = "1.0.0"

logger = logging.getLogger(__name__)

APP_START_TIME = time.perf_counter()


# ---------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------


class HealthResponse(BaseModel):
    """Response schema for the API health check."""

    status: str
    db_row_counts: dict[str, int]
    uptime_seconds: float
    version: str


# ---------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------

app = FastAPI(
    title="NIFTY 100 Financial Intelligence API",
    description="REST API for the NIFTY 100 Financial Intelligence Platform.",
    version=API_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)


# ---------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------
# Request logging middleware
# ---------------------------------------------------------------------


@app.middleware("http")
async def request_logging_middleware(
    request: Request,
    call_next,
):
    """
    Log HTTP method, path, status code,
    and response time for every request.
    """

    start_time = time.perf_counter()

    response = await call_next(request)

    elapsed_ms = (time.perf_counter() - start_time) * 1000

    logger.info(
        "%s %s -> %s %.2f ms",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )

    response.headers["X-Response-Time-ms"] = f"{elapsed_ms:.2f}"

    return response


# ---------------------------------------------------------------------
# Health endpoint
# ---------------------------------------------------------------------


@app.get(
    f"{API_PREFIX}/health",
    response_model=HealthResponse,
    tags=["Health"],
    summary="API and database health check",
)
def health_check() -> HealthResponse | JSONResponse:
    """
    Return API status, database row counts,
    uptime, and version.
    """

    table_counts: dict[str, int] = {}

    try:
        with get_db_connection() as connection:
            tables = connection.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                  AND name NOT LIKE 'sqlite_%'
                ORDER BY name
                """).fetchall()

            for table in tables:
                table_name = table["name"]

                count = connection.execute(f"""
                    SELECT COUNT(*) AS row_count
                    FROM "{table_name}"
                    """).fetchone()["row_count"]

                table_counts[table_name] = count

    except sqlite3.Error:
        logger.exception("Database health check failed")

        return JSONResponse(
            status_code=503,
            content={
                "status": "error",
                "db_row_counts": {},
                "uptime_seconds": round(
                    time.perf_counter() - APP_START_TIME,
                    2,
                ),
                "version": API_VERSION,
                "error": "Database unavailable",
            },
        )

    return HealthResponse(
        status="ok",
        db_row_counts=table_counts,
        uptime_seconds=round(
            time.perf_counter() - APP_START_TIME,
            2,
        ),
        version=API_VERSION,
    )


# ---------------------------------------------------------------------
# API Routers
# ---------------------------------------------------------------------

app.include_router(
    companies.router,
    prefix=API_PREFIX,
)

app.include_router(
    screener.router,
    prefix=API_PREFIX,
)

app.include_router(
    sectors.router,
    prefix=API_PREFIX,
)

app.include_router(
    peers.router,
    prefix=API_PREFIX,
)

app.include_router(
    valuation.router,
    prefix=API_PREFIX,
)

app.include_router(
    portfolio.router,
    prefix=API_PREFIX,
)

app.include_router(
    documents.router,
    prefix=API_PREFIX,
)

app.include_router(
    health.router,
    prefix=API_PREFIX,
)
