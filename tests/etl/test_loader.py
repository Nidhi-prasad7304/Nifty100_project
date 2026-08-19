"""
Day 41 — ETL Loader Unit Tests.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

# ---------------------------------------------------------------------
# Project root
# ---------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# ---------------------------------------------------------------------
# Loader imports
# ---------------------------------------------------------------------

from scripts.loader import load_all_excels, load_excel

# ---------------------------------------------------------------------
# Expected input files
# ---------------------------------------------------------------------

EXPECTED_FILES = [
    "companies.xlsx",
    "stock_prices.xlsx",
    "profitandloss.xlsx",
    "balancesheet.xlsx",
    "cashflow.xlsx",
    "market_cap.xlsx",
    "sectors.xlsx",
    "documents.xlsx",
    "analysis.xlsx",
    "financial_ratios.xlsx",
    "peer_groups.xlsx",
    "prosandcons.xlsx",
]


# ---------------------------------------------------------------------
# 1. Load all Excel files
# ---------------------------------------------------------------------


def test_load_all_excels():
    """All expected Excel files should be loaded."""

    data = load_all_excels()

    assert isinstance(data, dict)
    assert len(data) == 12


# ---------------------------------------------------------------------
# 2. Verify expected filenames are loaded
# ---------------------------------------------------------------------


def test_expected_files_loaded():
    """Verify all 12 expected datasets are returned."""

    data = load_all_excels()

    for filename in EXPECTED_FILES:
        dataset_name = filename.replace(".xlsx", "")
        assert dataset_name in data


# ---------------------------------------------------------------------
# 3. Companies loaded
# ---------------------------------------------------------------------


def test_companies_loaded():
    """Companies dataset should contain data."""

    df = load_excel("companies.xlsx")

    assert isinstance(df, pd.DataFrame)
    assert not df.empty


# ---------------------------------------------------------------------
# 4. Stock prices loaded
# ---------------------------------------------------------------------


def test_stock_prices_loaded():
    """Stock prices dataset should contain data."""

    df = load_excel("stock_prices.xlsx")

    assert isinstance(df, pd.DataFrame)
    assert len(df) > 0


# ---------------------------------------------------------------------
# 5. Profit & Loss loaded
# ---------------------------------------------------------------------


def test_profitandloss_loaded():
    """Profit & Loss dataset should contain data."""

    df = load_excel("profitandloss.xlsx")

    assert isinstance(df, pd.DataFrame)
    assert not df.empty


# ---------------------------------------------------------------------
# 6. Balance Sheet loaded
# ---------------------------------------------------------------------


def test_balancesheet_loaded():
    """Balance Sheet dataset should contain data."""

    df = load_excel("balancesheet.xlsx")

    assert isinstance(df, pd.DataFrame)
    assert not df.empty


# ---------------------------------------------------------------------
# 7. Cash Flow loaded
# ---------------------------------------------------------------------


def test_cashflow_loaded():
    """Cash Flow dataset should contain data."""

    df = load_excel("cashflow.xlsx")

    assert isinstance(df, pd.DataFrame)
    assert not df.empty


# ---------------------------------------------------------------------
# 8. Required columns in companies
# ---------------------------------------------------------------------


def test_companies_required_columns():
    """Companies dataset should contain the required columns."""

    df = load_excel("companies.xlsx")

    required_columns = {
        "id",
        "company_name",
    }

    assert required_columns.issubset(df.columns)


# ---------------------------------------------------------------------
# 9. Required columns in financial datasets
# ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "filename,required_columns",
    [
        (
            "profitandloss.xlsx",
            {"company_id", "year"},
        ),
        (
            "balancesheet.xlsx",
            {"company_id", "year"},
        ),
        (
            "cashflow.xlsx",
            {"company_id", "year"},
        ),
    ],
)
def test_financial_file_required_columns(
    filename,
    required_columns,
):
    """Financial datasets should contain company ID and year."""

    df = load_excel(filename)

    assert required_columns.issubset(df.columns)


# ---------------------------------------------------------------------
# 10. Missing file raises FileNotFoundError
# ---------------------------------------------------------------------


def test_file_not_found():
    """Missing Excel file should raise FileNotFoundError."""

    with pytest.raises(FileNotFoundError):
        load_excel("missing.xlsx")
