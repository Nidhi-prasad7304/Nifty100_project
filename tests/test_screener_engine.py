import pandas as pd

from src.analytics.screeners import (
    debt_free_blue_chip,
    dividend_champion,
    growth_accelerator,
    quality_compounder,
    turnaround_watch,
    value_pick,
)


def sample_df():
    return pd.DataFrame(
        {
            "company_name": ["A", "B", "C"],
            "return_on_equity_pct": [20, 10, 18],
            "debt_to_equity": [0.5, 2.5, 0.0],
            "free_cash_flow_cr": [100, -50, 250],
            "revenue_cagr_5yr": [16, 8, 20],
            "revenue_cagr_3yr": [12, 5, 18],
            "pat_cagr_5yr": [25, 10, 30],
            "price_to_earnings": [18, 30, 15],
            "price_to_book": [2.5, 5.0, 1.8],
            "dividend_yield_pct": [2.5, 0.5, 3.2],
            "dividend_payout_ratio_pct": [45, 95, 60],
            "sales": [8000, 3000, 12000],
            "debt_declining": [True, False, True],
        }
    )


def test_quality_compounder():
    df = sample_df()

    result = quality_compounder(df)

    assert len(result) == 2
    assert (result["return_on_equity_pct"] > 15).all()
    assert (result["debt_to_equity"] < 1).all()
    assert (result["free_cash_flow_cr"] > 0).all()
    assert (result["revenue_cagr_5yr"] > 10).all()


def test_value_pick():
    df = sample_df()

    result = value_pick(df)

    assert len(result) == 2
    assert (result["price_to_earnings"] < 20).all()
    assert (result["price_to_book"] < 3).all()
    assert (result["debt_to_equity"] < 2).all()
    assert (result["dividend_yield_pct"] > 1).all()


def test_growth_accelerator():
    df = sample_df()

    result = growth_accelerator(df)

    assert len(result) == 2
    assert (result["pat_cagr_5yr"] > 20).all()
    assert (result["revenue_cagr_5yr"] > 15).all()
    assert (result["debt_to_equity"] < 2).all()


def test_dividend_champion():
    df = sample_df()

    result = dividend_champion(df)

    assert len(result) == 2
    assert (result["dividend_yield_pct"] > 2).all()
    assert (result["dividend_payout_ratio_pct"] < 80).all()
    assert (result["free_cash_flow_cr"] > 0).all()


def test_debt_free_blue_chip():
    df = sample_df()

    result = debt_free_blue_chip(df)

    assert len(result) == 1
    assert (result["debt_to_equity"] == 0).all()
    assert (result["return_on_equity_pct"] > 12).all()
    assert (result["sales"] > 5000).all()


def test_turnaround_watch():
    df = sample_df()

    result = turnaround_watch(df)

    assert len(result) == 2
    assert (result["revenue_cagr_3yr"] > 10).all()
    assert (result["free_cash_flow_cr"] > 0).all()
    assert result["debt_declining"].all()


def test_empty_dataframe():
    df = sample_df().iloc[0:0]

    assert quality_compounder(df).empty
    assert value_pick(df).empty
    assert growth_accelerator(df).empty
    assert dividend_champion(df).empty
    assert debt_free_blue_chip(df).empty
    assert turnaround_watch(df).empty
