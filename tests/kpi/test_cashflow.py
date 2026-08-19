from src.analytics.cashflow import calculate_fcf


def test_positive_fcf():
    assert calculate_fcf(1000, -300) == 700


def test_negative_fcf():
    assert calculate_fcf(500, -900) == -400


def test_zero_fcf():
    assert calculate_fcf(500, -500) == 0


def test_none_operating():
    assert calculate_fcf(None, -300) is None


def test_none_investing():
    assert calculate_fcf(1000, None) is None


from src.analytics.cashflow import calculate_cfo_quality


def test_high_quality():
    _score, label = calculate_cfo_quality(
        [120, 130, 140, 150, 160],
        [100, 110, 120, 130, 140],
    )

    assert label == "High Quality"


def test_moderate():
    _score, label = calculate_cfo_quality(
        [70, 75, 80, 85, 90],
        [100, 100, 100, 100, 100],
    )

    assert label == "Moderate"


def test_accrual_risk():
    _score, label = calculate_cfo_quality(
        [20, 25, 30, 35, 40],
        [100, 100, 100, 100, 100],
    )

    assert label == "Accrual Risk"


def test_zero_pat():
    score, label = calculate_cfo_quality(
        [100, 100, 100, 100, 100],
        [100, 100, 0, 100, 100],
    )

    assert score is None
    assert label is None


def test_insufficient_years():
    score, label = calculate_cfo_quality(
        [100, 110],
        [90, 100],
    )

    assert score is None
    assert label is None


from src.analytics.cashflow import calculate_capex_intensity


def test_asset_light():
    value, label = calculate_capex_intensity(-100, 5000)

    assert value == 2.0
    assert label == "Asset Light"


def test_capex_moderate():
    value, label = calculate_capex_intensity(-250, 5000)

    assert value == 5.0
    assert label == "Moderate"


def test_capital_intensive():
    value, label = calculate_capex_intensity(-600, 5000)

    assert value == 12.0
    assert label == "Capital Intensive"


def test_zero_sales():
    value, label = calculate_capex_intensity(-500, 0)

    assert value is None
    assert label is None


def test_none_inputs():
    value, label = calculate_capex_intensity(None, 5000)

    assert value is None
    assert label is None


from src.analytics.cashflow import calculate_fcf_conversion_rate


def test_positive_conversion():
    assert calculate_fcf_conversion_rate(1200, -300, 1000) == 90.0


def test_negative_conversion():
    assert calculate_fcf_conversion_rate(500, -900, 1000) == -40.0


def test_zero_conversion():
    assert calculate_fcf_conversion_rate(500, -500, 1000) == 0.0


def test_zero_operating_profit():
    assert calculate_fcf_conversion_rate(1000, -300, 0) is None


def test_none_input():
    assert calculate_fcf_conversion_rate(None, -300, 1000) is None


from src.analytics.cashflow import classify_capital_allocation


def test_reinvestor():
    _, _, _, label = classify_capital_allocation(1000, -500, -200)

    assert label == "Reinvestor"


def test_shareholder_returns():
    _, _, _, label = classify_capital_allocation(1000, -500, -200, "High Quality")

    assert label == "Shareholder Returns"


def test_liquidating_assets():
    _, _, _, label = classify_capital_allocation(1000, 400, -200)

    assert label == "Liquidating Assets"


def test_distress():
    _, _, _, label = classify_capital_allocation(-100, 300, 500)

    assert label == "Distress Signal"


def test_growth_debt():
    _, _, _, label = classify_capital_allocation(-200, -500, 600)

    assert label == "Growth Funded by Debt"


def test_cash_accumulator():
    _, _, _, label = classify_capital_allocation(300, 100, 200)

    assert label == "Cash Accumulator"


def test_pre_revenue():
    _, _, _, label = classify_capital_allocation(-100, -200, -300)

    assert label == "Pre-Revenue"


def test_mixed():
    _, _, _, label = classify_capital_allocation(100, -200, 300)

    assert label == "Mixed"
