import re


def normalize_year(value):
    """
    Normalize financial year values.

    Returns:
        int year
        "TTM"
        None
    """
    if value is None:
        return None

    value = str(value).strip()

    if value == "":
        return None

    # Keep TTM
    if value.upper() == "TTM":
        return "TTM"

    # Four digit year
    match = re.search(r"(19|20)\d{2}", value)

    if match:
        year = int(match.group())

        if 1900 <= year <= 2099:
            return year

    # Two digit year format (Mar-24)
    match = re.search(r"-(\d{2})$", value)

    if match:
        short_year = int(match.group(1))

        if short_year <= 50:
            return 2000 + short_year
        else:
            return 1900 + short_year

    return None


def normalize_ticker(value):
    """
    Normalize stock ticker symbols.

    Examples:
        reliance.ns -> RELIANCE
        HDFC-BANK -> HDFCBANK
        tcs -> TCS
        AGTL -> ATGL
    """
    if value is None:
        return None

    ticker = str(value).upper().strip()

    ticker = ticker.replace(".NS", "")
    ticker = ticker.replace("-", "")
    ticker = ticker.replace(" ", "")

    # Correct known company ID mismatch
    if ticker == "AGTL":
        ticker = "ATGL"

    return ticker