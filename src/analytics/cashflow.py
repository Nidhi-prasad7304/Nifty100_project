# ============================================================
# Free Cash Flow
# ============================================================


def calculate_fcf(
    operating_activity: float | None,
    investing_activity: float | None,
) -> float | None:
    """
    Calculate Free Cash Flow (FCF).

    Formula:
        FCF = Operating Activity + Investing Activity

    Notes
    -----
    Investing activity is generally negative.
    Negative FCF is allowed.
    """

    if operating_activity is None or investing_activity is None:
        return None

    return round(
        operating_activity + investing_activity,
        2,
    )


# ============================================================
# CFO Quality
# ============================================================


def calculate_cfo_quality(
    cfo_values: list[float],
    pat_values: list[float],
) -> tuple[float | None, str | None]:
    """
    Calculate 5-year average CFO/PAT ratio.

    Returns
    -------
    (average_ratio, quality_label)

    Labels:
        High Quality
        Moderate
        Accrual Risk
    """

    if len(cfo_values) != len(pat_values):
        raise ValueError("CFO and PAT lists must have the same length.")

    if len(cfo_values) < 5:
        return None, None

    ratios = []

    # Use the latest 5 years
    for cfo, pat in zip(
        cfo_values[-5:],
        pat_values[-5:],
    ):
        if pat == 0:
            return None, None

        ratios.append(cfo / pat)

    avg_ratio = sum(ratios) / len(ratios)

    if avg_ratio > 1.0:
        label = "High Quality"

    elif avg_ratio >= 0.5:
        label = "Moderate"

    else:
        label = "Accrual Risk"

    return round(avg_ratio, 2), label


# ============================================================
# CapEx Intensity
# ============================================================


def calculate_capex_intensity(
    investing_activity: float | None,
    sales: float | None,
) -> tuple[float | None, str | None]:
    """
    Calculate CapEx Intensity.

    Formula:
        abs(Investing Activity) / Sales * 100

    Returns
    -------
    (capex_intensity, classification)
    """

    if investing_activity is None or sales is None:
        return None, None

    if sales == 0:
        return None, None

    intensity = (abs(investing_activity) / sales) * 100

    if intensity < 3:
        label = "Asset Light"

    elif intensity <= 8:
        label = "Moderate"

    else:
        label = "Capital Intensive"

    return round(intensity, 2), label


# ============================================================
# FCF Conversion Rate
# ============================================================


def calculate_fcf_conversion_rate(
    operating_activity: float | None,
    investing_activity: float | None,
    operating_profit: float | None,
) -> float | None:
    """
    Calculate Free Cash Flow Conversion Rate.

    Formula:
        FCF = Operating Activity + Investing Activity

        FCF Conversion Rate =
            FCF / Operating Profit * 100

    Returns
    -------
    float | None
    """

    if (
        operating_activity is None
        or investing_activity is None
        or operating_profit is None
    ):
        return None

    if operating_profit == 0:
        return None

    fcf = operating_activity + investing_activity

    conversion = (fcf / operating_profit) * 100

    return round(conversion, 2)


# ============================================================
# Cash Flow Sign
# ============================================================


def cashflow_sign(value: float) -> str:
    """
    Return '+' for non-negative cash flow,
    '-' for negative cash flow.
    """

    return "+" if value >= 0 else "-"


# ============================================================
# Capital Allocation Classification
# ============================================================


def classify_capital_allocation(
    operating_activity: float,
    investing_activity: float,
    financing_activity: float,
    cfo_quality_label: str | None = None,
) -> tuple[str, str, str, str]:
    """
    Classify capital allocation pattern.

    Returns
    -------
    (
        cfo_sign,
        cfi_sign,
        cff_sign,
        pattern_label
    )

    Capital Allocation Patterns
    ---------------------------
    1.  (+, -, -) -> Shareholder Returns / Reinvestor
    2.  (+, +, -) -> Liquidating Assets
    3.  (-, +, +) -> Distress Signal
    4.  (-, -, +) -> Growth Funded by Debt
    5.  (+, +, +) -> Cash Accumulator
    6.  (-, -, -) -> Pre-Revenue
    7.  (+, -, +) -> Mixed
    8.  (-, +, -) -> Reinvestor

    The 8th pattern was previously falling into
    "Other". It is now explicitly classified as
    "Reinvestor".
    """

    cfo = cashflow_sign(operating_activity)
    cfi = cashflow_sign(investing_activity)
    cff = cashflow_sign(financing_activity)

    pattern = (cfo, cfi, cff)

    # --------------------------------------------------------
    # 1. Positive CFO, Negative CFI, Negative CFF
    # --------------------------------------------------------
    if pattern == ("+", "-", "-"):
        if cfo_quality_label == "High Quality":
            label = "Shareholder Returns"

        else:
            label = "Reinvestor"

    # --------------------------------------------------------
    # 2. Positive CFO, Positive CFI, Negative CFF
    # --------------------------------------------------------
    elif pattern == ("+", "+", "-"):
        label = "Liquidating Assets"

    # --------------------------------------------------------
    # 3. Negative CFO, Positive CFI, Positive CFF
    # --------------------------------------------------------
    elif pattern == ("-", "+", "+"):
        label = "Distress Signal"

    # --------------------------------------------------------
    # 4. Negative CFO, Negative CFI, Positive CFF
    # --------------------------------------------------------
    elif pattern == ("-", "-", "+"):
        label = "Growth Funded by Debt"

    # --------------------------------------------------------
    # 5. Positive CFO, Positive CFI, Positive CFF
    # --------------------------------------------------------
    elif pattern == ("+", "+", "+"):
        label = "Cash Accumulator"

    # --------------------------------------------------------
    # 6. Negative CFO, Negative CFI, Negative CFF
    # --------------------------------------------------------
    elif pattern == ("-", "-", "-"):
        label = "Pre-Revenue"

    # --------------------------------------------------------
    # 7. Positive CFO, Negative CFI, Positive CFF
    # --------------------------------------------------------
    elif pattern == ("+", "-", "+"):
        label = "Mixed"

    # --------------------------------------------------------
    # 8. Negative CFO, Positive CFI, Negative CFF
    #
    # NEW:
    # Previously classified as "Other".
    # --------------------------------------------------------
    elif pattern == ("-", "+", "-"):
        label = "Reinvestor"

    # --------------------------------------------------------
    # Safety fallback
    # --------------------------------------------------------
    else:
        label = "Other"

    return (
        cfo,
        cfi,
        cff,
        label,
    )
