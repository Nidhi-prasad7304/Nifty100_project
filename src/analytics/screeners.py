import pandas as pd


def quality_compounder(df: pd.DataFrame) -> pd.DataFrame:
    return df[
        (df["return_on_equity_pct"] > 15)
        & (df["debt_to_equity"] < 1.0)
        & (df["free_cash_flow_cr"] > 0)
        & (df["revenue_cagr_5yr"] > 10)
    ]


def value_pick(df: pd.DataFrame) -> pd.DataFrame:
    return df[
        (df["price_to_earnings"] < 20)
        & (df["price_to_book"] < 3.0)
        & (df["debt_to_equity"] < 2.0)
        & (df["dividend_yield_pct"] > 1)
    ]


def growth_accelerator(df: pd.DataFrame) -> pd.DataFrame:
    return df[
        (df["pat_cagr_5yr"] > 20)
        & (df["revenue_cagr_5yr"] > 15)
        & (df["debt_to_equity"] < 2.0)
    ]


def dividend_champion(df: pd.DataFrame) -> pd.DataFrame:
    return df[
        (df["dividend_yield_pct"] > 2)
        & (df["dividend_payout_ratio_pct"] < 80)
        & (df["free_cash_flow_cr"] > 0)
    ]


def debt_free_blue_chip(df: pd.DataFrame) -> pd.DataFrame:
    return df[
        (df["debt_to_equity"] == 0)
        & (df["return_on_equity_pct"] > 12)
        & (df["sales"] > 5000)
    ]


def turnaround_watch(df: pd.DataFrame) -> pd.DataFrame:
    return df[
        (df["revenue_cagr_3yr"] > 10)
        & (df["free_cash_flow_cr"] > 0)
        & (df["debt_declining"] == True)
    ]
