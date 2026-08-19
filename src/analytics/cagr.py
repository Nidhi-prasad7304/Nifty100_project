def calculate_cagr(
    start_value: float, end_value: float, years: int
) -> tuple[float | None, str]:
    """
    Calculate CAGR with edge-case handling.

    Formula:
        CAGR = ((End / Start) ** (1 / Years) - 1) * 100

    Returns:
        (cagr_value, flag)

    Flags:
        OK
        DECLINE_TO_LOSS
        TURNAROUND
        BOTH_NEGATIVE
        ZERO_BASE
        INSUFFICIENT
    """

    # Validate years
    if years <= 0:
        return None, "INSUFFICIENT"

    # Zero base
    if start_value == 0:
        return None, "ZERO_BASE"

    # Positive -> Negative
    if start_value > 0 and end_value < 0:
        return None, "DECLINE_TO_LOSS"

    # Negative -> Positive
    if start_value < 0 and end_value > 0:
        return None, "TURNAROUND"

    # Negative -> Negative
    if start_value < 0 and end_value < 0:
        return None, "BOTH_NEGATIVE"

    # Normal CAGR
    cagr = ((end_value / start_value) ** (1 / years) - 1) * 100

    return cagr, "OK"


def compute_revenue_cagr(revenue_history: dict[int, float]) -> dict[str, float | None]:
    """
    Compute Revenue CAGR for 3Y, 5Y, and 10Y windows.

    Parameters
    ----------
    revenue_history : dict
        Dictionary mapping year -> revenue.
        Example:
        {
            2015: 1200,
            2016: 1350,
            ...
            2025: 3100
        }

    Returns
    -------
    dict
        {
            "revenue_cagr_3yr": value,
            "revenue_cagr_3yr_flag": flag,
            "revenue_cagr_5yr": value,
            "revenue_cagr_5yr_flag": flag,
            "revenue_cagr_10yr": value,
            "revenue_cagr_10yr_flag": flag,
        }
    """

    result = {}

    years = sorted(revenue_history.keys())

    latest_year = years[-1]

    for window in (3, 5, 10):
        value_key = f"revenue_cagr_{window}yr"
        flag_key = f"revenue_cagr_{window}yr_flag"

        start_year = latest_year - window

        if start_year not in revenue_history:
            result[value_key] = None
            result[flag_key] = "INSUFFICIENT"
            continue

        start_value = revenue_history[start_year]
        end_value = revenue_history[latest_year]

        cagr, flag = calculate_cagr(
            start_value=start_value, end_value=end_value, years=window
        )

        result[value_key] = cagr
        result[flag_key] = flag

    return result


def compute_pat_cagr(pat_history: dict[int, float]) -> dict[str, float | None]:
    """
    Compute PAT CAGR for 3Y, 5Y, and 10Y windows.

    Parameters
    ----------
    pat_history : dict
        Dictionary mapping year -> PAT (Net Profit).

    Returns
    -------
    dict
        {
            "pat_cagr_3yr": value,
            "pat_cagr_3yr_flag": flag,
            "pat_cagr_5yr": value,
            "pat_cagr_5yr_flag": flag,
            "pat_cagr_10yr": value,
            "pat_cagr_10yr_flag": flag,
        }
    """

    result = {}

    years = sorted(pat_history.keys())

    if not years:
        return {
            "pat_cagr_3yr": None,
            "pat_cagr_3yr_flag": "INSUFFICIENT",
            "pat_cagr_5yr": None,
            "pat_cagr_5yr_flag": "INSUFFICIENT",
            "pat_cagr_10yr": None,
            "pat_cagr_10yr_flag": "INSUFFICIENT",
        }

    latest_year = years[-1]

    for window in (3, 5, 10):
        value_key = f"pat_cagr_{window}yr"
        flag_key = f"pat_cagr_{window}yr_flag"

        start_year = latest_year - window

        if start_year not in pat_history:
            result[value_key] = None
            result[flag_key] = "INSUFFICIENT"
            continue

        start_value = pat_history[start_year]
        end_value = pat_history[latest_year]

        cagr, flag = calculate_cagr(
            start_value=start_value, end_value=end_value, years=window
        )

        result[value_key] = cagr
        result[flag_key] = flag

    return result


def compute_eps_cagr(eps_history: dict[int, float]) -> dict[str, float | None]:
    """
    Compute EPS CAGR for 3Y, 5Y, and 10Y windows.

    Parameters
    ----------
    eps_history : dict
        Dictionary mapping year -> EPS.

    Returns
    -------
    dict
        {
            "eps_cagr_3yr": value,
            "eps_cagr_3yr_flag": flag,
            "eps_cagr_5yr": value,
            "eps_cagr_5yr_flag": flag,
            "eps_cagr_10yr": value,
            "eps_cagr_10yr_flag": flag,
        }
    """

    result = {}

    years = sorted(eps_history.keys())

    if not years:
        return {
            "eps_cagr_3yr": None,
            "eps_cagr_3yr_flag": "INSUFFICIENT",
            "eps_cagr_5yr": None,
            "eps_cagr_5yr_flag": "INSUFFICIENT",
            "eps_cagr_10yr": None,
            "eps_cagr_10yr_flag": "INSUFFICIENT",
        }

    latest_year = years[-1]

    for window in (3, 5, 10):
        value_key = f"eps_cagr_{window}yr"
        flag_key = f"eps_cagr_{window}yr_flag"

        start_year = latest_year - window

        if start_year not in eps_history:
            result[value_key] = None
            result[flag_key] = "INSUFFICIENT"
            continue

        start_value = eps_history[start_year]
        end_value = eps_history[latest_year]

        cagr, flag = calculate_cagr(
            start_value=start_value, end_value=end_value, years=window
        )

        result[value_key] = cagr
        result[flag_key] = flag

    return result
