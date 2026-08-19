import time
from pathlib import Path

from streamlit.testing.v1 import AppTest

# ---------------------------------------------------------
# Project paths
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PAGE = PROJECT_ROOT / "src" / "dashboard" / "pages" / "02_profile.py"


# ---------------------------------------------------------
# Test tickers
# ---------------------------------------------------------

tickers = [
    "RELIANCE",
    "TCS",
    "INFY",
    "HDFCBANK",
    "ICICIBANK",
]


print()
print("==============================================")
print("Company Profile Performance Test")
print("Requirement: Each load < 3 seconds")
print("==============================================")
print()


results = []


for ticker in tickers:
    print(f"Testing {ticker}...")

    try:
        # -------------------------------------------------
        # Create AppTest using absolute page path
        # -------------------------------------------------

        at = AppTest.from_file(str(PAGE))

        # -------------------------------------------------
        # Initial page load
        # -------------------------------------------------

        at.run()

        # -------------------------------------------------
        # Enter ticker
        # -------------------------------------------------

        if len(at.text_input) == 0:
            raise RuntimeError("Company search text_input was not found.")

        search_box = at.text_input[0]

        search_box.set_value(ticker)

        # -------------------------------------------------
        # Run page after search
        # -------------------------------------------------

        at.run()

        # -------------------------------------------------
        # Find company selectbox
        # -------------------------------------------------

        if len(at.selectbox) == 0:
            raise RuntimeError("Company selectbox was not found.")

        selectbox = at.selectbox[0]

        matching_options = [
            option for option in selectbox.options if ticker.upper() in option.upper()
        ]

        if not matching_options:
            raise RuntimeError(
                f"No company option found for ticker {ticker}. "
                f"Available options: {selectbox.options[:10]}"
            )

        # -------------------------------------------------
        # Select company
        # -------------------------------------------------

        selectbox.select(matching_options[0])

        # -------------------------------------------------
        # Measure actual selected Company Profile load
        # -------------------------------------------------

        start = time.perf_counter()

        at.run()

        elapsed = time.perf_counter() - start

        # -------------------------------------------------
        # Validate result
        # -------------------------------------------------

        status = "PASS" if elapsed < 3.0 else "FAIL"

        print(f"{ticker:<12} {elapsed:>8.3f} sec   {status}")

        results.append((ticker, elapsed, status))

    except (OSError, RuntimeError, ValueError) as exc:
        print(f"{ticker:<12} ERROR: {exc}")

        results.append((ticker, None, "ERROR"))


# ---------------------------------------------------------
# Final results
# ---------------------------------------------------------

print()
print("==============================================")
print("Final Results")
print("==============================================")

for ticker, elapsed, status in results:
    if elapsed is None:
        print(f"{ticker:<12} ERROR")

    else:
        print(f"{ticker:<12} {elapsed:>8.3f} sec   {status}")


print()
print("==============================================")


failed = [result for result in results if result[2] != "PASS"]


if not failed:
    print("RESULT: PASS - All 5 Company Profile loads completed within 3 seconds.")

else:
    print(
        f"RESULT: NOT PASSED - {len(failed)} test(s) did not meet the 3-second target."
    )


print("==============================================")
print()
