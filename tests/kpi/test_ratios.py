from src.analytics.ratios import (
    asset_turnover,
    check_opm,
    debt_to_equity,
    high_leverage_flag,
    icr_label,
    icr_warning_flag,
    interest_coverage_ratio,
    net_debt,
    net_profit_margin,
    return_on_assets,
    return_on_capital_employed,
    return_on_equity,
)


# 1. Net Profit Margin - Normal Case
def test_net_profit_margin():
    assert net_profit_margin(100, 1000) == 10.0


# 2. Net Profit Margin - Sales = 0
def test_net_profit_margin_zero_sales():
    assert net_profit_margin(100, 0) is None


# 3. ROE - Normal Case
def test_return_on_equity():
    assert return_on_equity(120, 500, 300) == 15.0


# 4. ROE - Negative Equity
def test_return_on_equity_negative():
    assert return_on_equity(100, 50, -100) is None


# 5. ROCE - Normal Case
def test_return_on_capital_employed():
    assert return_on_capital_employed(150, 500, 300, 200) == 15.0


# 6. ROA - Normal Case
def test_return_on_assets():
    assert return_on_assets(120, 2000) == 6.0


# 7. ROA - Zero Assets
def test_return_on_assets_zero():
    assert return_on_assets(100, 0) is None


# 8. OPM Cross-check
def test_check_opm():
    assert check_opm(25.0, 23.5) is True


def test_debt_to_equity_debt_free():
    assert debt_to_equity(0, 100, 500) == 0


def test_debt_to_equity_normal():
    assert debt_to_equity(300, 100, 200) == 1.0


def test_debt_to_equity_zero_equity():
    assert debt_to_equity(100, 0, 0) is None


def test_high_leverage_flag_true():
    assert high_leverage_flag(6.2, "IT") is True


def test_high_leverage_flag_financials():
    assert high_leverage_flag(8.5, "Financials") is False


def test_high_leverage_flag_low_ratio():
    assert high_leverage_flag(3.0, "IT") is False


def test_interest_coverage_ratio_normal():
    assert interest_coverage_ratio(500, 50, 100) == 5.5


def test_interest_coverage_ratio_zero_interest():
    assert interest_coverage_ratio(800, 100, 0) is None


def test_icr_label_debt_free():
    assert icr_label(None) == "Debt Free"


def test_icr_label_normal():
    assert icr_label(3.5) == ""


def test_icr_warning_flag_true():
    assert icr_warning_flag(1.2) is True


def test_icr_warning_flag_false():
    assert icr_warning_flag(2.5) is False


def test_icr_warning_flag_none():
    assert icr_warning_flag(None) is False


def test_net_debt_positive():
    assert net_debt(500, 100) == 400


def test_net_debt_zero():
    assert net_debt(250, 250) == 0


def test_net_debt_negative():
    assert net_debt(150, 200) == -50


def test_asset_turnover_normal():
    assert asset_turnover(1000, 500) == 2.0


def test_asset_turnover_zero_assets():
    assert asset_turnover(1000, 0) is None
