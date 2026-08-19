from pathlib import Path
import pandas as pd

from .normalizer import normalize_year

FAILURES = []

PROCESSED_DATA_DIR = Path("data/processed")


def load_processed_data():
    """
    Load already cleaned and normalized Excel files
    from data/processed.

    No normalization or cleaning is performed here.
    """

    if not PROCESSED_DATA_DIR.exists():
        raise FileNotFoundError(
            f"Processed data directory not found: {PROCESSED_DATA_DIR}"
        )

    files = sorted(
        PROCESSED_DATA_DIR.glob("*_cleaned.xlsx")
    )

    if not files:
        raise FileNotFoundError(
            f"No cleaned Excel files found in {PROCESSED_DATA_DIR}"
        )

    datasets = {}

    for file_path in files:
        dataset_name = file_path.stem.replace("_cleaned", "")

        print(f"Loading processed: {file_path.name}")

        df = pd.read_excel(file_path)

        datasets[dataset_name] = df

        print(f"  {dataset_name}: {df.shape}")

    return datasets

def log_failure(rule_id, severity, dataset, column, message, row=None):
    FAILURES.append({
        "rule_id": rule_id,
        "severity": severity,
        "dataset": dataset,
        "column": column,
        "row": row,
        "message": message
    })
    
def check_unique(df, column, dataset):
    if column not in df.columns:
        print(f"Skipping DQ-01: Column '{column}' not found in {dataset}")
        return

    duplicate_rows = df[df[column].duplicated()]

    for idx in duplicate_rows.index:
        log_failure(
            "DQ-01",
            "CRITICAL",
            dataset,
            column,
            "Duplicate Primary Key",
            idx
        )

def check_null(df, column, dataset):
    if column not in df.columns:
        print(f"Skipping DQ-02: Column '{column}' not found in {dataset}")
        return

    null_rows = df[df[column].isnull()]

    for idx in null_rows.index:
        log_failure(
            "DQ-02",
            "CRITICAL",
            dataset,
            column,
            "Primary Key is NULL",
            idx
        )

def check_foreign_key(df, companies, dataset):
    if "company_id" not in df.columns:
        return

    invalid = df[~df["company_id"].isin(companies["id"])]

    for idx in invalid.index:
        log_failure(
            "DQ-03",
            "CRITICAL",
            dataset,
            "company_id",
            "Invalid Foreign Key",
            idx,
        )

def check_company_year(df, dataset):
    if not {"company_id", "year"}.issubset(df.columns):
        return

    duplicates = df[
        df.duplicated(
            subset=["company_id", "year"],
            keep="first"
        )
    ]

    for idx in duplicates.index:
        log_failure(
            "DQ-04",
            "WARNING",
            dataset,
            "",
            "Duplicate company-year",
            idx,
        )


def check_negative(df, column, dataset, rule):
    if column not in df.columns:
        print(f"Skipping {rule}: Column '{column}' not found in {dataset}")
        return

    rows = df[df[column] < 0]

    for idx in rows.index:
        log_failure(
            rule,
            "WARNING",
            dataset,
            column,
            "Negative Value",
            idx
        )

def check_balance_sheet(df):
    """
    DQ-05:
    Total Assets should equal Total Liabilities
    (1% tolerance)
    """

    required_columns = [
        "total_assets",
        "total_liabilities",
    ]

    for col in required_columns:
        if col not in df.columns:
            print(f"Skipping DQ-05: Column '{col}' not found.")
            return

    for idx, row in df.iterrows():

        if (
            pd.isna(row["total_assets"])
            or pd.isna(row["total_liabilities"])
        ):
            continue

        assets = row["total_assets"]
        liabilities = row["total_liabilities"]

        if assets == 0:
            continue

        difference = abs(assets - liabilities)
        tolerance = assets * 0.01  # 1%

        if difference > tolerance:
            log_failure(
                "DQ-05",
                "WARNING",
                "balancesheet",
                "total_assets",
                "Balance Sheet mismatch (>1%)",
                idx
            )

def check_opm(df):
    """
    DQ-06: Operating Profit Margin Cross-check
    Formula:
        (Operating Profit / Sales) * 100
    Allowed difference: ±1%
    """

    required_columns = [
        "sales",
        "operating_profit",
        "opm_percentage",
    ]

    for col in required_columns:
        if col not in df.columns:
            print(f"Skipping DQ-06: Column '{col}' not found.")
            return

    for idx, row in df.iterrows():

        if (
            pd.isna(row["sales"])
            or pd.isna(row["operating_profit"])
            or pd.isna(row["opm_percentage"])
        ):
            continue

        if row["sales"] == 0:
            continue

        calculated = (row["operating_profit"] / row["sales"]) * 100
        stored = row["opm_percentage"]

        if abs(calculated - stored) > 1:
            log_failure(
                "DQ-06",
                "WARNING",
                "profitandloss",
                "opm_percentage",
                (
                    f"Operating Profit Margin mismatch | "
                    f"Company: {row['company_id']} | "
                    f"Year: {row['year']} | "
                    f"Calculated: {calculated:.2f}% | "
                    f"Stored: {stored:.2f}%"
                    ),
                idx,
            )

        
def check_duplicate_rows(df, dataset):
    duplicates = df[df.duplicated()]

    for idx in duplicates.index:
        log_failure(
            "DQ-13",
            "CRITICAL",
            dataset,
            "",
            "Duplicate Record",
            idx
        )

def check_equity(df):
    """
    DQ-09: Equity should not be negative.
    Equity = Equity Capital + Reserves
    """

    required_columns = ["equity_capital", "reserves"]

    for col in required_columns:
        if col not in df.columns:
            print(f"Skipping DQ-09: Column '{col}' not found.")
            return

    for idx, row in df.iterrows():

        if pd.isna(row["equity_capital"]) or pd.isna(row["reserves"]):
            continue

        equity = row["equity_capital"] + row["reserves"]

        if equity < 0:
            log_failure(
                "DQ-09",
                "WARNING",
                "balancesheet",
                "equity_capital,reserves",
                "Negative Equity",
                idx
            )

def check_cashflow(df):
    """
    DQ-10:
    Net Cash Flow should equal

    Operating Activity +
    Investing Activity +
    Financing Activity
    """

    required_columns = [
        "operating_activity",
        "investing_activity",
        "financing_activity",
        "net_cash_flow",
    ]

    for col in required_columns:
        if col not in df.columns:
            print(f"Skipping DQ-10: Column '{col}' not found.")
            return

    for idx, row in df.iterrows():

        if (
            pd.isna(row["operating_activity"])
            or pd.isna(row["investing_activity"])
            or pd.isna(row["financing_activity"])
            or pd.isna(row["net_cash_flow"])
        ):
            continue

        calculated = (
            row["operating_activity"]
            + row["investing_activity"]
            + row["financing_activity"]
        )

        stored = row["net_cash_flow"]

        # Allow a tolerance of ±1
        if abs(calculated - stored) > 1:
            log_failure(
                "DQ-10",
                "WARNING",
                "cashflow",
                "net_cash_flow",
                "Cash Flow mismatch",
                idx
            )

def check_company_id(df, dataset):
    """
    DQ-11:
    company_id must not be NULL or blank.
    """

    if "company_id" not in df.columns:
        print(f"Skipping DQ-11: company_id not found in {dataset}")
        return

    invalid = df[
        df["company_id"].isna()
        | (df["company_id"].astype(str).str.strip() == "")
    ]

    for idx in invalid.index:
        log_failure(
            "DQ-11",
            "CRITICAL",
            dataset,
            "company_id",
            "Missing company_id",
            idx
        )

def check_year(df, dataset):
    """
    DQ-12:
    Year must be present and between 1900 and 2099.
    """

    if "year" not in df.columns:
        print(f"Skipping DQ-12: year not found in {dataset}")
        return

    for idx, value in df["year"].items():

        year = normalize_year(value)

        if year is None:
            log_failure(
                "DQ-12",
                "CRITICAL",
                dataset,
                "year",
                "Invalid year",
                idx,
            )
def check_market_cap(df):
    """
    DQ-15:
    Market Cap should be greater than zero.
    """

    if "market_cap_crore" not in df.columns:
        print("Skipping DQ-15: market_cap_crore not found.")
        return

    for idx, value in df["market_cap_crore"].items():

        if pd.isna(value):
            continue

        if value <= 0:
            log_failure(
                "DQ-15",
                "WARNING",
                "market_cap",
                "market_cap_crore",
                "Market Cap must be greater than zero",
                idx
            )

def main():
    global FAILURES

    # Reset failures every time validator is executed
    FAILURES = []

    datasets = load_processed_data()

    # ---------------------------------------------------------
    # Companies
    # ---------------------------------------------------------
    companies = datasets["companies"]

    print("\nCompanies loaded:", len(companies))
    print(companies[["id"]].head(20))

    check_unique(companies, "id", "companies")
    check_null(companies, "id", "companies")
    check_duplicate_rows(companies, "companies")

    # ---------------------------------------------------------
    # Financial Ratios
    # ---------------------------------------------------------
    financial_ratios = datasets["financial_ratios"]

    check_duplicate_rows(
        financial_ratios,
        "financial_ratios"
    )

    check_year(
        financial_ratios,
        "financial_ratios"
    )

    # ---------------------------------------------------------
    # Profit & Loss
    # ---------------------------------------------------------
    profitandloss = datasets["profitandloss"]

    check_duplicate_rows(
        profitandloss,
        "profitandloss"
    )

    check_company_id(
        profitandloss,
        "profitandloss"
    )

    check_year(
        profitandloss,
        "profitandloss"
    )

    check_foreign_key(
        profitandloss,
        companies,
        "profitandloss"
    )

    check_company_year(
        profitandloss,
        "profitandloss"
    )

    check_opm(profitandloss)

    check_negative(
        profitandloss,
        "sales",
        "profitandloss",
        "DQ-07"
    )

    print(profitandloss["year"].head(10))

    # ---------------------------------------------------------
    # Balance Sheet
    # ---------------------------------------------------------
    balancesheet = datasets["balancesheet"]

    check_duplicate_rows(
        balancesheet,
        "balancesheet"
    )

    check_company_id(
        balancesheet,
        "balancesheet"
    )

    check_year(
        balancesheet,
        "balancesheet"
    )

    check_foreign_key(
        balancesheet,
        companies,
        "balancesheet"
    )

    check_company_year(
        balancesheet,
        "balancesheet"
    )

    check_balance_sheet(balancesheet)

    print(
        balancesheet[
            [
                "company_id",
                "year",
                "equity_capital",
                "reserves",
                "total_liabilities",
                "total_assets",
            ]
        ].head(10)
    )

    check_negative(
        balancesheet,
        "total_assets",
        "balancesheet",
        "DQ-08"
    )

    check_equity(balancesheet)

    # ---------------------------------------------------------
    # Cash Flow
    # ---------------------------------------------------------
    cashflow = datasets["cashflow"]

    check_duplicate_rows(
        cashflow,
        "cashflow"
    )

    check_cashflow(cashflow)

    check_company_id(
        cashflow,
        "cashflow"
    )

    check_year(
        cashflow,
        "cashflow"
    )

    check_foreign_key(
        cashflow,
        companies,
        "cashflow"
    )

    check_company_year(
        cashflow,
        "cashflow"
    )

    # ---------------------------------------------------------
    # Market Cap
    # ---------------------------------------------------------
    market_cap = datasets["market_cap"]

    check_duplicate_rows(
        market_cap,
        "market_cap"
    )

    check_company_id(
        market_cap,
        "market_cap"
    )

    check_year(
        market_cap,
        "market_cap"
    )

    check_market_cap(market_cap)

    # ---------------------------------------------------------
    # Stock Prices
    # ---------------------------------------------------------
    stock_prices = datasets["stock_prices"]

    check_duplicate_rows(
        stock_prices,
        "stock_prices"
    )

    check_company_id(
        stock_prices,
        "stock_prices"
    )

    # ---------------------------------------------------------
    # Analysis
    # ---------------------------------------------------------
    analysis = datasets["analysis"]

    check_duplicate_rows(
        analysis,
        "analysis"
    )

    check_company_id(
        analysis,
        "analysis"
    )

    check_foreign_key(
        analysis,
        companies,
        "analysis"
    )

    check_company_year(
        analysis,
        "analysis"
    )

    # ---------------------------------------------------------
    # Documents
    # ---------------------------------------------------------
    documents = datasets["documents"]

    check_duplicate_rows(
        documents,
        "documents"
    )

    check_company_id(
        documents,
        "documents"
    )

    # ---------------------------------------------------------
    # Peer Groups
    # ---------------------------------------------------------
    peer_groups = datasets["peer_groups"]

    check_duplicate_rows(
        peer_groups,
        "peer_groups"
    )

    check_company_id(
        peer_groups,
        "peer_groups"
    )

    # ---------------------------------------------------------
    # Pros & Cons
    # ---------------------------------------------------------
    prosandcons = datasets["prosandcons"]

    check_duplicate_rows(
        prosandcons,
        "prosandcons"
    )

    check_company_id(
        prosandcons,
        "prosandcons"
    )

    # ---------------------------------------------------------
    # Sectors
    # ---------------------------------------------------------
    sectors = datasets["sectors"]

    check_duplicate_rows(
        sectors,
        "sectors"
    )

    # ---------------------------------------------------------
    # Generate Validation Report
    # ---------------------------------------------------------
    Path("reports").mkdir(exist_ok=True)

    report = pd.DataFrame(FAILURES)

    report.to_csv(
        "reports/validation_failures.csv",
        index=False
    )

    print("\nValidation completed.")
    print(f"Total issues found: {len(FAILURES)}")
    print(
        "Report saved to "
        "reports/validation_failures.csv"
    )

    critical = [
        x
        for x in FAILURES
        if x["severity"] == "CRITICAL"
    ]

    if critical:
        raise Exception(
            f"ETL stopped. "
            f"{len(critical)} CRITICAL validation failures found."
        )


if __name__ == "__main__":
    main()