import pytest

from scripts.normalizer import normalize_ticker, normalize_year

# ---------- normalize_year ----------


@pytest.mark.parametrize(
    "value,expected",
    [
        ("2024", 2024),
        ("FY2023", 2023),
        ("Year 2022", 2022),
        ("2025-26", 2025),
        ("2019 Annual Report", 2019),
        (2021, 2021),
        ("1999", 1999),
        ("2000", 2000),
        ("2099", 2099),
        # TTM support
        ("TTM", "TTM"),
        ("ttm", "TTM"),
        (" TTM ", "TTM"),
        ("", None),
        (" ", None),
        ("N/A", None),
        ("None", None),
        ("abc", None),
        ("FY-XX", None),
        (None, None),
        ("1888", None),
        ("2200", None),
        ("Mar-24", 2024),
        ("Mar-13", 2013),
        ("Mar-99", 1999),
        ("Mar-00", 2000),
    ],
)
def test_normalize_year(value, expected):
    assert normalize_year(value) == expected


# ---------- normalize_ticker ----------


@pytest.mark.parametrize(
    "value,expected",
    [
        ("INFY", "INFY"),
        ("infy", "INFY"),
        (" infy ", "INFY"),
        ("infy.ns", "INFY"),
        ("SBIN.NS", "SBIN"),
        ("reliance.ns", "RELIANCE"),
        ("HDFC-BANK", "HDFCBANK"),
        (" HDFC-BANK ", "HDFCBANK"),
        ("TCS", "TCS"),
        ("tcs", "TCS"),
        ("LT", "LT"),
        ("M&M", "M&M"),
        ("ABC XYZ", "ABCXYZ"),
        ("A-B-C", "ABC"),
        ("A B C", "ABC"),
        ("", ""),
        (" ", ""),
        (None, None),
    ],
)
def test_normalize_ticker(value, expected):
    assert normalize_ticker(value) == expected
