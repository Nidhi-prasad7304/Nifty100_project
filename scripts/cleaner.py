from pathlib import Path
import pandas as pd


PROCESSED_DATA_DIR = Path("data/processed")


def clean_dataframe(
    df,
    master_ids,
    file_name=None,
):
    """
    Clean an already-normalized DataFrame.

    Removes:
        1. NULL company IDs
        2. Blank company IDs
        3. Exact duplicate rows
        4. Duplicate business data within the same company
           when IDs are different
        5. Unmatched company IDs
        6. Empty cashflow rows

    Duplicate business-data rule:
        If two rows have the same company_id and identical
        business/financial data, but different database IDs,
        keep the first row and remove the duplicate.

        The company_id is INCLUDED in the duplicate comparison.
        Only the database "id" column is ignored.

    Example:

        id | company_id | year      | sales | profit
        ------------------------------------------------
        37 | TCS        | Mar 2024  | 1000  | 200
        38 | TCS        | Mar 2024  | 1000  | 200

        -> Keep one row.

        id | company_id | year      | sales | profit
        ------------------------------------------------
        37 | TCS        | Mar 2024  | 1000  | 200
        61 | ABB        | Mar 2024  | 1000  | 200

        -> Keep both rows because company_id is different.

    Saves the cleaned DataFrame to:
        data/processed/

    Returns:
        cleaned DataFrame
    """

    # Create cleaned-data folder
    PROCESSED_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # --------------------------------------------------------
    # 1. REMOVE NULL IDs
    # --------------------------------------------------------

    if "company_id" in df.columns:

        before = len(df)

        df = df.dropna(
            subset=["company_id"]
        )

        null_removed = before - len(df)

        if null_removed:
            print(
                f"  Null IDs removed: "
                f"{null_removed}"
            )

        # ----------------------------------------------------
        # 2. REMOVE BLANK IDs
        # ----------------------------------------------------

        before = len(df)

        df = df[
            df["company_id"]
            .astype(str)
            .str.strip()
            != ""
        ].copy()

        blank_removed = before - len(df)

        if blank_removed:
            print(
                f"  Blank IDs removed: "
                f"{blank_removed}"
            )

        # ----------------------------------------------------
        # 3. REMOVE EXACT DUPLICATE ROWS
        # ----------------------------------------------------

        before = len(df)

        df = df.drop_duplicates(
            keep="first"
        )

        duplicate_removed = (
            before - len(df)
        )

        if duplicate_removed:
            print(
                f"  Exact duplicate rows removed: "
                f"{duplicate_removed}"
            )

        # ----------------------------------------------------
        # 4. REMOVE DUPLICATE BUSINESS DATA
        #    WITH DIFFERENT DATABASE IDs
        # ----------------------------------------------------
        #
        # IMPORTANT:
        #
        # Only "id" is ignored during duplicate detection.
        #
        # "company_id" remains part of the comparison.
        #
        # Therefore:
        #
        # Same company + same business data + different id
        #     -> duplicate -> remove
        #
        # Different company + same business data
        #     -> NOT duplicate -> keep both
        #
        # Example:
        #
        # id | company_id | year      | operating | ...
        # ------------------------------------------------
        # 37 | TCS        | Mar 2014  | 1000      | ...
        # 38 | TCS        | Mar 2014  | 1000      | ...
        #
        # -> One row removed.
        #
        # But:
        #
        # id | company_id | year      | operating | ...
        # ------------------------------------------------
        # 37 | TCS        | Mar 2014  | 1000      | ...
        # 61 | ABB        | Mar 2014  | 1000      | ...
        #
        # -> Both rows kept.
        # ----------------------------------------------------

        before = len(df)

        duplicate_data_columns = [
            column
            for column in df.columns
            if column != "id"
        ]

        if duplicate_data_columns:

            df = df.drop_duplicates(
                subset=duplicate_data_columns,
                keep="first"
            ).copy()

        duplicate_data_removed = (
            before - len(df)
        )

        if duplicate_data_removed:
            print(
                f"  Duplicate business data with "
                f"different IDs removed: "
                f"{duplicate_data_removed}"
            )

        # ----------------------------------------------------
        # 5. REMOVE UNMATCHED IDs
        # ----------------------------------------------------

        before = len(df)

        df = df[
            df["company_id"].isin(
                master_ids
            )
        ].copy()

        unmatched_removed = (
            before - len(df)
        )

        if unmatched_removed:
            print(
                f"  Unmatched IDs removed: "
                f"{unmatched_removed}"
            )

    # --------------------------------------------------------
    # 6. REMOVE EMPTY CASHFLOW ROWS
    # --------------------------------------------------------

    if all(
        column in df.columns
        for column in [
            "operating_activity",
            "investing_activity",
            "financing_activity",
            "net_cash_flow",
        ]
    ):

        before = len(df)

        df = df.dropna(
            subset=[
                "operating_activity",
                "investing_activity",
                "financing_activity",
                "net_cash_flow",
            ],
            how="all"
        ).copy()

        empty_cashflow_removed = (
            before - len(df)
        )

        if empty_cashflow_removed:
            print(
                f"  Empty cashflow rows removed: "
                f"{empty_cashflow_removed}"
            )

    # --------------------------------------------------------
    # FINAL ROW COUNT
    # --------------------------------------------------------

    print(
        f"  Rows remaining: {len(df)}"
    )

    # --------------------------------------------------------
    # SAVE CLEANED FILE
    # --------------------------------------------------------

    if file_name:

        output_name = (
            Path(file_name).stem
            + "_cleaned.xlsx"
        )

        output_path = (
            PROCESSED_DATA_DIR
            / output_name
        )

        df.to_excel(
            output_path,
            index=False
        )

        print(
            f"  Saved cleaned file: "
            f"{output_path}"
        )

    return df.reset_index(drop=True)