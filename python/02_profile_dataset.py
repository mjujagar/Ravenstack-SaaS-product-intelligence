"""Profile all RavenStack source datasets.

Creates table, column, key, relationship, and date-quality reports.
"""

from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw" / "kaggle_saas"
DOCUMENTATION_DIR = PROJECT_ROOT / "documentation"

DOCUMENTATION_DIR.mkdir(parents=True, exist_ok=True)

FILES = {
    "accounts": "ravenstack_accounts.csv",
    "subscriptions": "ravenstack_subscriptions.csv",
    "feature_usage": "ravenstack_feature_usage.csv",
    "support_tickets": "ravenstack_support_tickets.csv",
    "churn_events": "ravenstack_churn_events.csv",
}

PRIMARY_KEYS = {
    "accounts": "account_id",
    "subscriptions": "subscription_id",
    "feature_usage": "usage_id",
    "support_tickets": "ticket_id",
    "churn_events": "churn_event_id",
}

RELATIONSHIPS = [
    {
        "child_table": "subscriptions",
        "child_column": "account_id",
        "parent_table": "accounts",
        "parent_column": "account_id",
    },
    {
        "child_table": "feature_usage",
        "child_column": "subscription_id",
        "parent_table": "subscriptions",
        "parent_column": "subscription_id",
    },
    {
        "child_table": "support_tickets",
        "child_column": "account_id",
        "parent_table": "accounts",
        "parent_column": "account_id",
    },
    {
        "child_table": "churn_events",
        "child_column": "account_id",
        "parent_table": "accounts",
        "parent_column": "account_id",
    },
]

DATE_COLUMNS = {
    "accounts": ["signup_date"],
    "subscriptions": ["start_date", "end_date"],
    "feature_usage": ["usage_date"],
    "support_tickets": ["submitted_at", "closed_at"],
    "churn_events": ["churn_date"],
}


def load_datasets() -> dict[str, pd.DataFrame]:
    """Load every CSV file into a pandas DataFrame."""
    datasets: dict[str, pd.DataFrame] = {}

    for table_name, filename in FILES.items():
        file_path = RAW_DATA_DIR / filename

        if not file_path.exists():
            raise FileNotFoundError(f"Missing source file: {file_path}")

        datasets[table_name] = pd.read_csv(
            file_path,
            low_memory=False,
        )

    return datasets


def create_table_profile(
    datasets: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    """Create one summary row for each dataset."""
    records: list[dict[str, object]] = []

    for table_name, dataframe in datasets.items():
        total_cells = dataframe.shape[0] * dataframe.shape[1]
        missing_cells = int(dataframe.isna().sum().sum())

        missing_percentage = (
            (missing_cells / total_cells) * 100
            if total_cells > 0
            else 0
        )

        records.append(
            {
                "table_name": table_name,
                "row_count": len(dataframe),
                "column_count": len(dataframe.columns),
                "full_duplicate_rows": int(
                    dataframe.duplicated().sum()
                ),
                "missing_cells": missing_cells,
                "missing_cell_percentage": round(
                    missing_percentage,
                    2,
                ),
            }
        )

    return pd.DataFrame(records)


def create_column_profile(
    datasets: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    """Profile every column in every table."""
    records: list[dict[str, object]] = []

    for table_name, dataframe in datasets.items():
        row_count = len(dataframe)

        for column_name in dataframe.columns:
            series = dataframe[column_name]
            missing_count = int(series.isna().sum())

            sample_values = (
                series.dropna()
                .astype(str)
                .drop_duplicates()
                .head(3)
                .tolist()
            )

            records.append(
                {
                    "table_name": table_name,
                    "column_name": column_name,
                    "pandas_data_type": str(series.dtype),
                    "row_count": row_count,
                    "non_null_count": int(series.notna().sum()),
                    "missing_count": missing_count,
                    "missing_percentage": round(
                        (
                            missing_count / row_count * 100
                            if row_count > 0
                            else 0
                        ),
                        2,
                    ),
                    "unique_value_count": int(
                        series.nunique(dropna=True)
                    ),
                    "sample_values": " | ".join(sample_values),
                }
            )

    return pd.DataFrame(records)


def create_primary_key_profile(
    datasets: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    """Check missing and duplicate values in intended primary keys."""
    records: list[dict[str, object]] = []

    for table_name, key_column in PRIMARY_KEYS.items():
        dataframe = datasets[table_name]

        if key_column not in dataframe.columns:
            records.append(
                {
                    "table_name": table_name,
                    "primary_key": key_column,
                    "missing_key_count": None,
                    "duplicate_key_count": None,
                    "unique_key_count": None,
                    "key_status": "COLUMN MISSING",
                }
            )
            continue

        missing_count = int(
            dataframe[key_column].isna().sum()
        )

        duplicate_count = int(
            dataframe[key_column]
            .duplicated(keep=False)
            .sum()
        )

        unique_count = int(
            dataframe[key_column].nunique(dropna=True)
        )

        key_status = (
            "PASS"
            if missing_count == 0 and duplicate_count == 0
            else "FAIL"
        )

        records.append(
            {
                "table_name": table_name,
                "primary_key": key_column,
                "missing_key_count": missing_count,
                "duplicate_key_count": duplicate_count,
                "unique_key_count": unique_count,
                "key_status": key_status,
            }
        )

    return pd.DataFrame(records)


def create_relationship_profile(
    datasets: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    """Check whether foreign-key values exist in parent tables."""
    records: list[dict[str, object]] = []

    for relationship in RELATIONSHIPS:
        child_table = relationship["child_table"]
        child_column = relationship["child_column"]
        parent_table = relationship["parent_table"]
        parent_column = relationship["parent_column"]

        child_values = datasets[child_table][child_column]
        parent_values = set(
            datasets[parent_table][parent_column]
            .dropna()
            .unique()
        )

        orphan_mask = (
            child_values.notna()
            & ~child_values.isin(parent_values)
        )

        orphan_rows = int(orphan_mask.sum())
        orphan_keys = int(
            child_values[orphan_mask].nunique()
        )

        records.append(
            {
                "child_table": child_table,
                "child_column": child_column,
                "parent_table": parent_table,
                "parent_column": parent_column,
                "orphan_row_count": orphan_rows,
                "orphan_key_count": orphan_keys,
                "relationship_status": (
                    "PASS" if orphan_rows == 0 else "FAIL"
                ),
            }
        )

    return pd.DataFrame(records)


def create_date_profile(
    datasets: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    """Check date ranges and invalid date values."""
    records: list[dict[str, object]] = []

    for table_name, date_columns in DATE_COLUMNS.items():
        dataframe = datasets[table_name]

        for column_name in date_columns:
            parsed_dates = pd.to_datetime(
                dataframe[column_name],
                errors="coerce",
            )

            original_non_null = int(
                dataframe[column_name].notna().sum()
            )

            parsed_non_null = int(
                parsed_dates.notna().sum()
            )

            invalid_date_count = (
                original_non_null - parsed_non_null
            )

            records.append(
                {
                    "table_name": table_name,
                    "date_column": column_name,
                    "earliest_date": (
                        parsed_dates.min()
                        if parsed_non_null > 0
                        else None
                    ),
                    "latest_date": (
                        parsed_dates.max()
                        if parsed_non_null > 0
                        else None
                    ),
                    "missing_date_count": int(
                        dataframe[column_name].isna().sum()
                    ),
                    "invalid_date_count": invalid_date_count,
                }
            )

    return pd.DataFrame(records)


def save_report(
    dataframe: pd.DataFrame,
    filename: str,
) -> None:
    """Save a report as a CSV file."""
    output_path = DOCUMENTATION_DIR / filename
    dataframe.to_csv(output_path, index=False)
    print(f"[CREATED] {output_path}")


def main() -> None:
    """Run the complete source-data profiling process."""
    print("Loading source datasets...\n")

    datasets = load_datasets()

    table_profile = create_table_profile(datasets)
    column_profile = create_column_profile(datasets)
    key_profile = create_primary_key_profile(datasets)
    relationship_profile = create_relationship_profile(datasets)
    date_profile = create_date_profile(datasets)

    save_report(
        table_profile,
        "01_table_profile.csv",
    )
    save_report(
        column_profile,
        "02_column_profile.csv",
    )
    save_report(
        key_profile,
        "03_primary_key_profile.csv",
    )
    save_report(
        relationship_profile,
        "04_relationship_profile.csv",
    )
    save_report(
        date_profile,
        "05_date_profile.csv",
    )

    print("\nTable summary:")
    print(table_profile.to_string(index=False))

    print("\nPrimary-key validation:")
    print(key_profile.to_string(index=False))

    print("\nRelationship validation:")
    print(relationship_profile.to_string(index=False))

    print("\nDataset profiling completed successfully.")


if __name__ == "__main__":
    main()
