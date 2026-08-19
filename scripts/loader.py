from pathlib import Path
import pandas as pd

from .normalizer import normalize_ticker, normalize_year
from .cleaner import clean_dataframe

RAW_DATA_DIR = Path("data/raw")


HEADER1_FILES = {
    "companies",
    "profitandloss",
    "analysis",
    "balancesheet",
    "cashflow",
    "documents",
    "prosandcons",
}


def load_excel(file_path):
    """
    Load one Excel file.

    No rows are removed here.
    """

    file_path = Path(file_path)

    if file_path.parent == Path("."):
        file_path = RAW_DATA_DIR / file_path

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    if file_path.stem in HEADER1_FILES:
        df = pd.read_excel(file_path, header=1)
    else:
        df = pd.read_excel(file_path)

    return df


def transform_ids(df):
    """
    Normalize company IDs.

    Does not remove rows.
    """

    if "company_id" in df.columns:
        df["company_id"] = df["company_id"].apply(
            normalize_ticker
        )

    if "id" in df.columns:
        df["id"] = df["id"].apply(
            normalize_ticker
        )

    return df


def transform_years(df):
    """
    Normalize year values.

    Does not remove rows.
    """

    if "year" in df.columns:
        df["year"] = df["year"].apply(
            normalize_year
        )

    return df


def load_all_excels():

    data = {}

    files = sorted(
        RAW_DATA_DIR.glob("*.xlsx")
    )

    if not files:
        raise FileNotFoundError(
            f"No Excel files found in {RAW_DATA_DIR}"
        )


    # ========================================================
    # 1. LOAD COMPANIES MASTER FIRST
    # ========================================================

    companies_file = (
        RAW_DATA_DIR / "companies.xlsx"
    )

    if not companies_file.exists():
        raise FileNotFoundError(
            "companies.xlsx is required."
        )

    print(
        f"Loading {companies_file.name}"
    )

    companies = load_excel(
        companies_file
    )

    # ========================================================
    # NORMALIZE MASTER
    # ========================================================

    companies = transform_ids(
        companies
    )

    companies = transform_years(
        companies
    )

    data["companies"] = companies

    # ========================================================
    # 2. CREATE MASTER COMPANY ID SET
    # ========================================================

    if "id" not in companies.columns:
        raise ValueError(
            "companies.xlsx must contain an 'id' column."
        )

    master_ids = set(
        companies["id"].dropna()
    )

    print(
        f"Master company IDs: {len(master_ids)}"
    )

    # ========================================================
    # 3. SAVE CLEANED COMPANIES MASTER
    # ========================================================

    processed_dir = Path("data/processed")

    processed_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    companies_output = (
        processed_dir
        / "companies_cleaned.xlsx"
    )

    companies.to_excel(
        companies_output,
        index=False
    )

    print(
        f"Saved: {companies_output}"
    )

    # ========================================================
    # 4. PROCESS OTHER FILES
    # ========================================================

    for file_path in files:

        if file_path.name == "companies.xlsx":
            continue

        print(
            f"\nLoading {file_path.name}"
        )

        df = load_excel(
            file_path
        )

        # ====================================================
        # NORMALIZATION
        # ====================================================

        df = transform_ids(
            df
        )

        df = transform_years(
            df
        )

        # ====================================================
        # CLEANING
        # ====================================================

        df = clean_dataframe(
            df,
            master_ids,
            file_path.name
        )

        data[file_path.stem] = df

    return data

PROCESSED_DATA_DIR = Path("data/processed")


def load_processed_excels():
    """
    Load already cleaned Excel files from data/processed.

    No additional cleaning is performed here.
    """

    data = {}

    files = sorted(
        PROCESSED_DATA_DIR.glob("*.xlsx")
    )

    if not files:
        raise FileNotFoundError(
            f"No Excel files found in {PROCESSED_DATA_DIR}"
        )

    for file_path in files:

        print(
            f"Loading processed file: {file_path.name}"
        )

        df = pd.read_excel(file_path)

        # Remove "_cleaned" suffix from filename
        table_name = file_path.stem.replace(
            "_cleaned",
            ""
        )

        data[table_name] = df

    return data

if __name__ == "__main__":

    datasets = load_all_excels()

    print(
        "\n" + "=" * 80
    )

    print(
        "LOADED + NORMALIZED + CLEANED"
    )

    print(
        "=" * 80
    )

    print(
        f"\nLoaded {len(datasets)} datasets\n"
    )

    for name, df in datasets.items():

        print(
            f"{name}: {df.shape}"
        )