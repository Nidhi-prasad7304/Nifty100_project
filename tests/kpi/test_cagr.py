from src.analytics.cagr import (
    calculate_cagr,
    compute_eps_cagr,
    compute_pat_cagr,
    compute_revenue_cagr,
)


def test_normal_cagr():
    cagr, flag = calculate_cagr(100, 200, 5)
    assert round(cagr, 2) == 14.87
    assert flag == "OK"


def test_decline_to_loss():
    cagr, flag = calculate_cagr(100, -50, 5)
    assert cagr is None
    assert flag == "DECLINE_TO_LOSS"


def test_turnaround():
    cagr, flag = calculate_cagr(-100, 50, 5)
    assert cagr is None
    assert flag == "TURNAROUND"


def test_both_negative():
    cagr, flag = calculate_cagr(-100, -50, 5)
    assert cagr is None
    assert flag == "BOTH_NEGATIVE"


def test_zero_base():
    cagr, flag = calculate_cagr(0, 100, 5)
    assert cagr is None
    assert flag == "ZERO_BASE"


def test_insufficient_years():
    cagr, flag = calculate_cagr(100, 200, 0)
    assert cagr is None
    assert flag == "INSUFFICIENT"


def test_same_value():
    cagr, flag = calculate_cagr(100, 100, 5)
    assert cagr == 0.0
    assert flag == "OK"


def test_positive_growth():
    cagr, flag = calculate_cagr(500, 1000, 10)
    assert round(cagr, 2) == 7.18
    assert flag == "OK"


def test_negative_growth():
    cagr, flag = calculate_cagr(1000, 500, 10)
    assert round(cagr, 2) == -6.70
    assert flag == "OK"


def test_one_year_growth():
    cagr, flag = calculate_cagr(100, 120, 1)
    assert round(cagr, 2) == 20.00
    assert flag == "OK"


# ---------------------------------------------------------
# Revenue CAGR
# ---------------------------------------------------------


def test_compute_revenue_cagr():
    revenue_history = {
        2020: 100,
        2021: 110,
        2022: 121,
        2023: 133.1,
        2024: 146.41,
        2025: 161.051,
    }

    result = compute_revenue_cagr(revenue_history)

    assert round(result["revenue_cagr_3yr"], 2) == 10.00
    assert result["revenue_cagr_3yr_flag"] == "OK"

    assert round(result["revenue_cagr_5yr"], 2) == 10.00
    assert result["revenue_cagr_5yr_flag"] == "OK"

    assert result["revenue_cagr_10yr"] is None
    assert result["revenue_cagr_10yr_flag"] == "INSUFFICIENT"


def test_compute_revenue_cagr_missing_year():
    revenue_history = {
        2020: 100,
        2021: 110,
        2023: 130,
        2024: 140,
        2025: 150,
    }

    result = compute_revenue_cagr(revenue_history)

    assert result["revenue_cagr_3yr"] is None
    assert result["revenue_cagr_3yr_flag"] == "INSUFFICIENT"


# ---------------------------------------------------------
# PAT CAGR
# ---------------------------------------------------------


def test_compute_pat_cagr():
    pat_history = {
        2020: 100,
        2021: 110,
        2022: 121,
        2023: 133.1,
        2024: 146.41,
        2025: 161.051,
    }

    result = compute_pat_cagr(pat_history)

    assert round(result["pat_cagr_3yr"], 2) == 10.00
    assert result["pat_cagr_3yr_flag"] == "OK"

    assert round(result["pat_cagr_5yr"], 2) == 10.00
    assert result["pat_cagr_5yr_flag"] == "OK"


def test_compute_pat_cagr_empty():
    result = compute_pat_cagr({})

    assert result["pat_cagr_3yr"] is None
    assert result["pat_cagr_3yr_flag"] == "INSUFFICIENT"

    assert result["pat_cagr_5yr"] is None
    assert result["pat_cagr_5yr_flag"] == "INSUFFICIENT"

    assert result["pat_cagr_10yr"] is None
    assert result["pat_cagr_10yr_flag"] == "INSUFFICIENT"


# ---------------------------------------------------------
# EPS CAGR
# ---------------------------------------------------------


def test_compute_eps_cagr():
    eps_history = {
        2020: 10,
        2021: 11,
        2022: 12.1,
        2023: 13.31,
        2024: 14.641,
        2025: 16.1051,
    }

    result = compute_eps_cagr(eps_history)

    assert round(result["eps_cagr_3yr"], 2) == 10.00
    assert result["eps_cagr_3yr_flag"] == "OK"

    assert round(result["eps_cagr_5yr"], 2) == 10.00
    assert result["eps_cagr_5yr_flag"] == "OK"


def test_compute_eps_cagr_turnaround():
    eps_history = {
        2022: -10,
        2023: -5,
        2024: 2,
        2025: 10,
    }

    result = compute_eps_cagr(eps_history)

    assert result["eps_cagr_3yr"] is None
    assert result["eps_cagr_3yr_flag"] == "TURNAROUND"


def test_compute_eps_cagr_zero_base():
    eps_history = {
        2022: 0,
        2023: 10,
        2024: 15,
        2025: 20,
    }

    result = compute_eps_cagr(eps_history)

    assert result["eps_cagr_3yr"] is None
    assert result["eps_cagr_3yr_flag"] == "ZERO_BASE"
