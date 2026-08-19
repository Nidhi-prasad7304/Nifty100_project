"""
Profitability Ratio Engine
Sprint 2 - Day 08
"""


def net_profit_margin(net_profit: float, sales: float) -> float | None:
    """
    Net Profit Margin = (Net Profit / Sales) × 100

    Returns:
        float: Percentage
        None : If sales is zero
    """
    if sales == 0:
        return None

    return (net_profit / sales) * 100


def operating_profit_margin(operating_profit: float, sales: float) -> float | None:
    """
    Operating Profit Margin = (Operating Profit / Sales) × 100

    Returns None if sales is zero.
    """
    if sales == 0:
        return None

    return (operating_profit / sales) * 100


def return_on_equity(
    net_profit: float, equity_capital: float, reserves: float
) -> float | None:
    """
    ROE = Net Profit / (Equity Capital + Reserves) × 100

    Returns None if Equity + Reserves <= 0.
    """
    equity = equity_capital + reserves

    if equity <= 0:
        return None

    return (net_profit / equity) * 100


def return_on_capital_employed(
    ebit: float, equity_capital: float, reserves: float, borrowings: float
) -> float | None:
    """
    ROCE = EBIT / (Equity + Reserves + Borrowings) × 100

    Returns None if total capital employed <= 0.
    """
    capital_employed = equity_capital + reserves + borrowings

    if capital_employed <= 0:
        return None

    return (ebit / capital_employed) * 100


def return_on_assets(net_profit: float, total_assets: float) -> float | None:
    """
    ROA = Net Profit / Total Assets × 100

    Returns None if total assets is zero.
    """
    if total_assets == 0:
        return None

    return (net_profit / total_assets) * 100


import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def check_opm(calculated_opm: float, stored_opm: float) -> bool:
    """
    Compare calculated OPM with the stored OPM.

    Returns:
        True  -> Difference > 1%
        False -> Difference <= 1% or invalid values
    """
    if calculated_opm is None or stored_opm is None:
        return False

    difference = abs(calculated_opm - stored_opm)

    if difference > 1:
        logger.warning(
            f"OPM mismatch: Calculated={calculated_opm:.2f}% | "
            f"Stored={stored_opm:.2f}% | "
            f"Difference={difference:.2f}%"
        )
        return True

    return False


if __name__ == "__main__":
    calculated = operating_profit_margin(250, 1000)  # 25%
    stored = 24.4

    print("Calculated OPM:", calculated)
    print("Stored OPM:", stored)
    print("Mismatch:", check_opm(calculated, stored))


def evaluate_roce(
    roce: float | None,
    broad_sector: str,
    financial_sector_benchmark: float = 15.0,
    standard_threshold: float = 15.0,
):
    """
    Evaluate ROCE against the appropriate benchmark.

    Financial companies:
        Compare against sector benchmark.

    Other companies:
        Compare against the standard threshold.

    Returns:
        True  -> Meets benchmark
        False -> Below benchmark
        None  -> Invalid ROCE
    """

    if roce is None:
        return None

    if broad_sector.lower() == "financials":
        return roce >= financial_sector_benchmark

    return roce >= standard_threshold


if __name__ == "__main__":
    roce = return_on_capital_employed(
        ebit=200,
        equity_capital=500,
        reserves=300,
        borrowings=200,
    )

    print("ROCE:", roce)

    print(
        "Financial:",
        evaluate_roce(
            roce,
            "Financials",
            financial_sector_benchmark=18,
        ),
    )

    print(
        "IT:",
        evaluate_roce(
            roce,
            "Information Technology",
            standard_threshold=15,
        ),
    )


def debt_to_equity(borrowings, equity_capital, reserves):
    """
    Calculate Debt-to-Equity Ratio.

    Formula:
        borrowings / (equity_capital + reserves)

    Rules:
    - Return 0 if borrowings are zero.
    - Return None if total equity is zero.
    """

    if borrowings == 0:
        return 0

    total_equity = equity_capital + reserves

    if total_equity == 0:
        return None

    return borrowings / total_equity


def high_leverage_flag(de_ratio, sector):
    """
    Return True if a company has very high leverage.

    Rule:
    - D/E > 5
    - Company is NOT in the Financials sector
    """

    if de_ratio is None:
        return False

    return de_ratio > 5 and sector != "Financials"


def interest_coverage_ratio(operating_profit, other_income, interest):
    """
    Calculate Interest Coverage Ratio (ICR).

    Formula:
        (operating_profit + other_income) / interest

    Rules:
    - Return None if interest is zero.
    """

    if interest == 0:
        return None

    return (operating_profit + other_income) / interest


def icr_label(icr):
    """
    Return a display label for Interest Coverage Ratio.

    Rules:
    - If ICR is None, return "Debt Free"
    - Otherwise, return an empty string
    """

    if icr is None:
        return "Debt Free"

    return ""


def icr_warning_flag(icr):
    """
    Return True if a company has a low Interest Coverage Ratio.

    Rules:
    - ICR < 1.5 -> True
    - ICR >= 1.5 -> False
    - ICR is None -> False
    """

    if icr is None:
        return False

    return icr < 1.5


def net_debt(borrowings, investments):
    """
    Calculate Net Debt.

    Formula:
        Net Debt = Borrowings - Investments
    """

    return borrowings - investments


def asset_turnover(sales, total_assets):
    """
    Calculate Asset Turnover Ratio.

    Formula:
        sales / total_assets

    Rules:
    - Return None if total_assets is zero.
    """

    if total_assets == 0:
        return None

    return sales / total_assets
