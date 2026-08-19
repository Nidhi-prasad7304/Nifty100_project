import numpy as np
import pandas as pd

from src.analytics.cashflow_kpis import (
    cagr,
    calculate_capex_intensity,
    calculate_cfo_quality,
    calculate_fcf_cagr,
    calculate_fcf_conversion,
    capital_allocation_label,
    classify_capex_intensity,
    classify_cfo_quality,
    detect_deleveraging,
    detect_distress,
    latest_five_years,
    safe_ratio,
)

# =========================================================
# classify_cfo_quality()
# =========================================================


def test_classify_cfo_quality_high():
    assert classify_cfo_quality(1.2) == "High Quality"


def test_classify_cfo_quality_moderate():
    assert classify_cfo_quality(0.8) == "Moderate"


def test_classify_cfo_quality_accrual_risk():
    assert classify_cfo_quality(0.3) == "Accrual Risk"


def test_classify_cfo_quality_nan():
    assert classify_cfo_quality(np.nan) == "Insufficient Data"


# =========================================================
# classify_capex_intensity()
# =========================================================


def test_classify_capex_asset_light():
    assert classify_capex_intensity(2.5) == "Asset Light"


def test_classify_capex_moderate():
    assert classify_capex_intensity(5.0) == "Moderate"


def test_classify_capex_capital_intensive():
    assert classify_capex_intensity(10.0) == "Capital Intensive"


def test_classify_capex_nan():
    assert classify_capex_intensity(np.nan) == "Insufficient Data"


# =========================================================
# safe_ratio()
# =========================================================


def test_safe_ratio_normal():
    assert safe_ratio(100, 50) == 2.0


def test_safe_ratio_zero_denominator():
    assert np.isnan(safe_ratio(100, 0))


def test_safe_ratio_none_numerator():
    assert np.isnan(safe_ratio(None, 100))


def test_safe_ratio_none_denominator():
    assert np.isnan(safe_ratio(100, None))


# =========================================================
# cagr()
# =========================================================


def test_fcf_cagr_normal():
    result = cagr(100, 200, 4)

    assert round(result, 2) == 18.92


def test_fcf_cagr_negative_start():
    assert np.isnan(cagr(-100, 200, 4))


def test_fcf_cagr_negative_end():
    assert np.isnan(cagr(100, -200, 4))


def test_fcf_cagr_zero_start():
    assert np.isnan(cagr(0, 200, 4))


def test_fcf_cagr_missing_value():
    assert np.isnan(cagr(None, 200, 4))


# =========================================================
# latest_five_years()
# =========================================================


def test_latest_five_years_consecutive():
    df = pd.DataFrame(
        {
            "year": [2019, 2020, 2021, 2022, 2023],
            "fcf": [100, 110, 120, 130, 140],
        }
    )

    result = latest_five_years(df)

    assert len(result) == 5
    assert result["year"].tolist() == [2019, 2020, 2021, 2022, 2023]


def test_latest_five_years_not_enough_data():
    df = pd.DataFrame(
        {
            "year": [2021, 2022, 2023, 2024],
            "fcf": [100, 110, 120, 130],
        }
    )

    result = latest_five_years(df)

    assert result.empty


def test_latest_five_years_non_consecutive():
    df = pd.DataFrame(
        {
            "year": [2019, 2020, 2022, 2023, 2024],
            "fcf": [100, 110, 120, 130, 140],
        }
    )

    result = latest_five_years(df)

    assert result.empty


# =========================================================
# calculate_cfo_quality()
# =========================================================


def test_calculate_cfo_quality():
    df = pd.DataFrame(
        {
            "year": [2020, 2021, 2022, 2023, 2024],
            "cfo": [120, 130, 140, 150, 160],
            "net_profit": [100, 100, 100, 100, 100],
        }
    )

    result = calculate_cfo_quality(df)

    assert round(result, 2) == 1.40


def test_calculate_cfo_quality_zero_pat():
    df = pd.DataFrame(
        {
            "year": [2020, 2021, 2022, 2023, 2024],
            "cfo": [100, 100, 100, 100, 100],
            "net_profit": [100, 0, 100, 100, 100],
        }
    )

    result = calculate_cfo_quality(df)

    # Zero-PAT year is excluded
    assert round(result, 2) == 1.0


def test_calculate_cfo_quality_insufficient_years():
    df = pd.DataFrame(
        {
            "year": [2023, 2024],
            "cfo": [100, 110],
            "net_profit": [90, 100],
        }
    )

    result = calculate_cfo_quality(df)

    assert np.isnan(result)


# =========================================================
# calculate_capex_intensity()
# =========================================================


def test_calculate_capex_intensity():
    df = pd.DataFrame(
        {
            "year": [2023],
            "sales": [5000],
            "cfi": [-250],
        }
    )

    result = calculate_capex_intensity(df)

    assert result == 5.0


def test_calculate_capex_intensity_zero_sales():
    df = pd.DataFrame(
        {
            "year": [2023],
            "sales": [0],
            "cfi": [-250],
        }
    )

    result = calculate_capex_intensity(df)

    assert np.isnan(result)


# =========================================================
# calculate_fcf_cagr()
# =========================================================


def test_calculate_fcf_cagr():
    df = pd.DataFrame(
        {
            "year": [2020, 2021, 2022, 2023, 2024],
            "fcf": [100, 110, 121, 133.1, 146.41],
        }
    )

    result = calculate_fcf_cagr(df)

    assert round(result, 2) == 10.0


def test_calculate_fcf_cagr_negative_fcf():
    df = pd.DataFrame(
        {
            "year": [2020, 2021, 2022, 2023, 2024],
            "fcf": [-100, -50, 10, 50, 100],
        }
    )

    result = calculate_fcf_cagr(df)

    assert np.isnan(result)


# =========================================================
# calculate_fcf_conversion()
# =========================================================


def test_calculate_fcf_conversion():
    df = pd.DataFrame(
        {
            "year": [2024],
            "fcf": [900],
            "net_profit": [1000],
        }
    )

    result = calculate_fcf_conversion(df)

    assert result == 90.0


def test_calculate_fcf_conversion_zero_pat():
    df = pd.DataFrame(
        {
            "year": [2024],
            "fcf": [900],
            "net_profit": [0],
        }
    )

    result = calculate_fcf_conversion(df)

    assert np.isnan(result)


# =========================================================
# detect_distress()
# =========================================================


def test_detect_distress_true():
    df = pd.DataFrame(
        {
            "year": [2023, 2024],
            "cfo": [100, -50],
            "cff": [-100, 200],
        }
    )

    assert detect_distress(df) is True


def test_detect_distress_false_positive_cfo():
    df = pd.DataFrame(
        {
            "year": [2024],
            "cfo": [100],
            "cff": [200],
        }
    )

    assert detect_distress(df) is False


def test_detect_distress_false_negative_cff():
    df = pd.DataFrame(
        {
            "year": [2024],
            "cfo": [-100],
            "cff": [-200],
        }
    )

    assert detect_distress(df) is False


# =========================================================
# detect_deleveraging()
# =========================================================


def test_detect_deleveraging_true():
    df = pd.DataFrame(
        {
            "year": [2023, 2024],
            "cff": [100, -100],
            "borrowings": [500, 400],
        }
    )

    assert detect_deleveraging(df) is True


def test_detect_deleveraging_false_when_borrowings_increase():
    df = pd.DataFrame(
        {
            "year": [2023, 2024],
            "cff": [100, -100],
            "borrowings": [500, 600],
        }
    )

    assert detect_deleveraging(df) is False


def test_detect_deleveraging_false_when_cff_positive():
    df = pd.DataFrame(
        {
            "year": [2023, 2024],
            "cff": [100, 100],
            "borrowings": [500, 400],
        }
    )

    assert detect_deleveraging(df) is False


def test_detect_deleveraging_insufficient_data():
    df = pd.DataFrame(
        {
            "year": [2024],
            "cff": [-100],
            "borrowings": [400],
        }
    )

    assert detect_deleveraging(df) is False


# =========================================================
# capital_allocation_label()
# =========================================================


def test_capital_allocation_distress():
    result = capital_allocation_label(
        True,
        False,
        "Asset Light",
        120,
    )

    assert result == "Distress / External Financing"


def test_capital_allocation_deleveraging():
    result = capital_allocation_label(
        False,
        True,
        "Asset Light",
        120,
    )

    assert result == "Deleveraging"


def test_capital_allocation_capital_intensive():
    result = capital_allocation_label(
        False,
        False,
        "Capital Intensive",
        80,
    )

    assert result == "Capital Intensive Investment"


def test_capital_allocation_asset_light_strong_conversion():
    result = capital_allocation_label(
        False,
        False,
        "Asset Light",
        120,
    )

    assert result == "Cash Generative / Asset Light"


def test_capital_allocation_asset_light():
    result = capital_allocation_label(
        False,
        False,
        "Asset Light",
        80,
    )

    assert result == "Asset Light"


def test_capital_allocation_moderate():
    result = capital_allocation_label(
        False,
        False,
        "Moderate",
        80,
    )

    assert result == "Balanced Capital Allocation"


def test_capital_allocation_insufficient():
    result = capital_allocation_label(
        False,
        False,
        "Insufficient Data",
        np.nan,
    )

    assert result == "Insufficient Data"
