import pandas as pd

from scripts import validator


def clear_failures():
    validator.FAILURES.clear()


def get_last_failure():
    assert validator.FAILURES
    return validator.FAILURES[-1]


def test_dq01_duplicate_primary_key():
    clear_failures()

    df = pd.DataFrame(
        {
            "id": [1, 1],
        }
    )

    validator.check_unique(df, "id", "companies")

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-01"
    assert failure["severity"] == "CRITICAL"


def test_dq02_null_primary_key():
    clear_failures()

    df = pd.DataFrame(
        {
            "id": [1, None],
        }
    )

    validator.check_null(df, "id", "companies")

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-02"
    assert failure["severity"] == "CRITICAL"


def test_dq03_invalid_foreign_key():
    clear_failures()

    df = pd.DataFrame(
        {
            "company_id": [999],
        }
    )

    companies = pd.DataFrame(
        {
            "id": [1, 2, 3],
        }
    )

    validator.check_foreign_key(
        df,
        companies,
        "profitandloss",
    )

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-03"
    assert failure["severity"] == "CRITICAL"


def test_dq04_duplicate_company_year():
    clear_failures()

    df = pd.DataFrame(
        {
            "company_id": [1, 1],
            "year": [2024, 2024],
        }
    )

    validator.check_company_year(
        df,
        "profitandloss",
    )

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-04"
    assert failure["severity"] == "WARNING"


def test_dq05_balance_sheet_mismatch():
    clear_failures()

    df = pd.DataFrame(
        {
            "total_assets": [1000],
            "total_liabilities": [900],
        }
    )

    validator.check_balance_sheet(df)

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-05"
    assert failure["severity"] == "WARNING"


def test_dq06_opm_cross_check():
    clear_failures()

    df = pd.DataFrame(
        {
            "company_id": ["TEST"],
            "year": [2024],
            "sales": [1000],
            "operating_profit": [200],
            "opm_percentage": [30],
        }
    )

    validator.check_opm(df)

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-06"
    assert failure["severity"] == "WARNING"


def test_dq07_negative_sales():
    clear_failures()

    df = pd.DataFrame(
        {
            "sales": [-100],
        }
    )

    validator.check_negative(
        df,
        "sales",
        "profitandloss",
        "DQ-07",
    )

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-07"
    assert failure["severity"] == "WARNING"


def test_dq08_negative_total_assets():
    clear_failures()

    df = pd.DataFrame(
        {
            "total_assets": [-500],
        }
    )

    validator.check_negative(
        df,
        "total_assets",
        "balancesheet",
        "DQ-08",
    )

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-08"
    assert failure["severity"] == "WARNING"


def test_dq09_negative_equity():
    clear_failures()

    df = pd.DataFrame(
        {
            "equity_capital": [100],
            "reserves": [-200],
        }
    )

    validator.check_equity(df)

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-09"
    assert failure["severity"] == "WARNING"


def test_dq10_cashflow_mismatch():
    clear_failures()

    df = pd.DataFrame(
        {
            "operating_activity": [100],
            "investing_activity": [-50],
            "financing_activity": [20],
            "net_cash_flow": [500],
        }
    )

    validator.check_cashflow(df)

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-10"
    assert failure["severity"] == "WARNING"


def test_dq11_missing_company_id():
    clear_failures()

    df = pd.DataFrame(
        {
            "company_id": [None],
        }
    )

    validator.check_company_id(
        df,
        "profitandloss",
    )

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-11"
    assert failure["severity"] == "CRITICAL"


def test_dq12_invalid_year():
    clear_failures()

    df = pd.DataFrame(
        {
            "year": [1800],
        }
    )

    validator.check_year(
        df,
        "financial_ratios",
    )

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-12"
    assert failure["severity"] == "CRITICAL"


def test_dq13_duplicate_record():
    clear_failures()

    df = pd.DataFrame(
        {
            "company_id": [1, 1],
            "year": [2024, 2024],
            "value": [100, 100],
        }
    )

    validator.check_duplicate_rows(
        df,
        "profitandloss",
    )

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-13"
    assert failure["severity"] == "CRITICAL"


def test_dq15_invalid_market_cap():
    clear_failures()

    df = pd.DataFrame(
        {
            "market_cap_crore": [0],
        }
    )

    validator.check_market_cap(df)

    failure = get_last_failure()

    assert failure["rule_id"] == "DQ-15"
    assert failure["severity"] == "WARNING"
