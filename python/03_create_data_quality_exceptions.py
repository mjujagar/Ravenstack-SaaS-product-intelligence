"""Create a structured data-quality exception log.

The script validates identifiers, dates, subscription lifecycle rules,
and churn consistency across the RavenStack SaaS datasets.
"""

from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_DATA_DIR = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "kaggle_saas"
)

PROCESSED_DATA_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
)

DOCUMENTATION_DIR = (
    PROJECT_ROOT
    / "documentation"
)

PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
DOCUMENTATION_DIR.mkdir(parents=True, exist_ok=True)


def convert_to_boolean(series: pd.Series) -> pd.Series:
    """Convert common text and numeric values into Boolean values."""
    normalised = (
        series.astype(str)
        .str.strip()
        .str.lower()
    )

    return normalised.isin(
        ["true", "1", "yes", "y"]
    )


def add_exception(
    exceptions: list[dict[str, object]],
    rule_id: str,
    rule_name: str,
    source_table: str,
    record_id: object,
    severity: str,
    issue_description: str,
) -> None:
    """Add one data-quality exception to the exception list."""
    exceptions.append(
        {
            "rule_id": rule_id,
            "rule_name": rule_name,
            "source_table": source_table,
            "record_id": record_id,
            "severity": severity,
            "issue_description": issue_description,
            "resolution_status": "Open",
        }
    )


def load_datasets() -> dict[str, pd.DataFrame]:
    """Load all required source datasets."""
    datasets = {
        "accounts": pd.read_csv(
            RAW_DATA_DIR / "ravenstack_accounts.csv"
        ),
        "subscriptions": pd.read_csv(
            RAW_DATA_DIR / "ravenstack_subscriptions.csv"
        ),
        "feature_usage": pd.read_csv(
            RAW_DATA_DIR / "ravenstack_feature_usage.csv"
        ),
        "support_tickets": pd.read_csv(
            RAW_DATA_DIR / "ravenstack_support_tickets.csv"
        ),
        "churn_events": pd.read_csv(
            RAW_DATA_DIR / "ravenstack_churn_events.csv"
        ),
    }

    datasets["accounts"]["signup_date"] = pd.to_datetime(
        datasets["accounts"]["signup_date"],
        errors="coerce",
    )

    datasets["subscriptions"]["start_date"] = pd.to_datetime(
        datasets["subscriptions"]["start_date"],
        errors="coerce",
    )

    datasets["subscriptions"]["end_date"] = pd.to_datetime(
        datasets["subscriptions"]["end_date"],
        errors="coerce",
    )

    datasets["feature_usage"]["usage_date"] = pd.to_datetime(
        datasets["feature_usage"]["usage_date"],
        errors="coerce",
    )

    datasets["churn_events"]["churn_date"] = pd.to_datetime(
        datasets["churn_events"]["churn_date"],
        errors="coerce",
    )

    return datasets


def check_duplicate_usage_ids(
    usage: pd.DataFrame,
    exceptions: list[dict[str, object]],
) -> None:
    """Check whether usage IDs are unique."""
    duplicate_counts = (
        usage["usage_id"]
        .value_counts()
    )

    duplicate_counts = duplicate_counts[
        duplicate_counts > 1
    ]

    duplicate_rows = usage[
        usage["usage_id"].isin(
            duplicate_counts.index
        )
    ]

    for _, row in duplicate_rows.iterrows():
        usage_id = row["usage_id"]
        occurrence_count = int(
            duplicate_counts.loc[usage_id]
        )

        add_exception(
            exceptions=exceptions,
            rule_id="DQ-001",
            rule_name="Usage ID must be unique",
            source_table="feature_usage",
            record_id=usage_id,
            severity="High",
            issue_description=(
                f"usage_id appears "
                f"{occurrence_count} times."
            ),
        )


def check_usage_dates(
    usage: pd.DataFrame,
    subscriptions: pd.DataFrame,
    exceptions: list[dict[str, object]],
) -> None:
    """Validate usage dates against subscription periods."""
    usage_with_subscription = usage.merge(
        subscriptions[
            [
                "subscription_id",
                "start_date",
                "end_date",
            ]
        ],
        on="subscription_id",
        how="left",
        validate="many_to_one",
    )

    before_start = usage_with_subscription[
        usage_with_subscription["usage_date"]
        < usage_with_subscription["start_date"]
    ]

    for _, row in before_start.iterrows():
        add_exception(
            exceptions=exceptions,
            rule_id="DQ-002",
            rule_name=(
                "Usage date must not precede "
                "subscription start"
            ),
            source_table="feature_usage",
            record_id=row["usage_id"],
            severity="Critical",
            issue_description=(
                f"Usage date {row['usage_date'].date()} "
                f"precedes subscription start "
                f"{row['start_date'].date()}."
            ),
        )

    after_end = usage_with_subscription[
        usage_with_subscription["end_date"].notna()
        & (
            usage_with_subscription["usage_date"]
            > usage_with_subscription["end_date"]
        )
    ]

    for _, row in after_end.iterrows():
        add_exception(
            exceptions=exceptions,
            rule_id="DQ-003",
            rule_name=(
                "Usage date must not exceed "
                "subscription end"
            ),
            source_table="feature_usage",
            record_id=row["usage_id"],
            severity="High",
            issue_description=(
                f"Usage date {row['usage_date'].date()} "
                f"exceeds subscription end "
                f"{row['end_date'].date()}."
            ),
        )


def check_churn_consistency(
    accounts: pd.DataFrame,
    churn_events: pd.DataFrame,
    exceptions: list[dict[str, object]],
) -> None:
    """Compare account churn flags with churn-event history."""
    churn_account_ids = set(
        churn_events["account_id"]
        .dropna()
        .unique()
    )

    account_churn_flag = convert_to_boolean(
        accounts["churn_flag"]
    )

    has_churn_event = accounts["account_id"].isin(
        churn_account_ids
    )

    mismatch_mask = (
        account_churn_flag
        != has_churn_event
    )

    mismatched_accounts = accounts[mismatch_mask].copy()

    for row_index, row in mismatched_accounts.iterrows():
        add_exception(
            exceptions=exceptions,
            rule_id="DQ-004",
            rule_name=(
                "Account churn flag must agree "
                "with churn-event history"
            ),
            source_table="accounts",
            record_id=row["account_id"],
            severity="High",
            issue_description=(
                "Account churn flag is "
                f"{bool(account_churn_flag.loc[row_index])}, "
                "while churn-event history indicates "
                f"{bool(has_churn_event.loc[row_index])}."
            ),
        )


def check_subscription_flags(
    subscriptions: pd.DataFrame,
    exceptions: list[dict[str, object]],
) -> None:
    """Identify subscriptions marked as both upgraded and downgraded."""
    upgraded = convert_to_boolean(
        subscriptions["upgrade_flag"]
    )

    downgraded = convert_to_boolean(
        subscriptions["downgrade_flag"]
    )

    overlapping_flags = subscriptions[
        upgraded & downgraded
    ]

    for _, row in overlapping_flags.iterrows():
        add_exception(
            exceptions=exceptions,
            rule_id="DQ-005",
            rule_name=(
                "Upgrade and downgrade flags "
                "require clarification"
            ),
            source_table="subscriptions",
            record_id=row["subscription_id"],
            severity="Medium",
            issue_description=(
                "The subscription is marked as both "
                "upgraded and downgraded."
            ),
        )


def check_subscription_dates(
    accounts: pd.DataFrame,
    subscriptions: pd.DataFrame,
    exceptions: list[dict[str, object]],
) -> None:
    """Validate subscription dates against account signup dates."""
    subscription_accounts = subscriptions.merge(
        accounts[
            [
                "account_id",
                "signup_date",
            ]
        ],
        on="account_id",
        how="left",
        validate="many_to_one",
    )

    before_signup = subscription_accounts[
        subscription_accounts["start_date"]
        < subscription_accounts["signup_date"]
    ]

    for _, row in before_signup.iterrows():
        add_exception(
            exceptions=exceptions,
            rule_id="DQ-006",
            rule_name=(
                "Subscription must not start "
                "before account signup"
            ),
            source_table="subscriptions",
            record_id=row["subscription_id"],
            severity="Critical",
            issue_description=(
                f"Subscription started on "
                f"{row['start_date'].date()}, "
                f"before account signup on "
                f"{row['signup_date'].date()}."
            ),
        )

    invalid_end_dates = subscriptions[
        subscriptions["end_date"].notna()
        & (
            subscriptions["end_date"]
            < subscriptions["start_date"]
        )
    ]

    for _, row in invalid_end_dates.iterrows():
        add_exception(
            exceptions=exceptions,
            rule_id="DQ-007",
            rule_name=(
                "Subscription end date must not "
                "precede start date"
            ),
            source_table="subscriptions",
            record_id=row["subscription_id"],
            severity="Critical",
            issue_description=(
                f"Subscription end date "
                f"{row['end_date'].date()} "
                f"precedes start date "
                f"{row['start_date'].date()}."
            ),
        )


def create_summary(
    exceptions_dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """Summarise exceptions by validation rule."""
    if exceptions_dataframe.empty:
        return pd.DataFrame(
            columns=[
                "rule_id",
                "rule_name",
                "severity",
                "source_table",
                "exception_count",
            ]
        )

    return (
        exceptions_dataframe
        .groupby(
            [
                "rule_id",
                "rule_name",
                "severity",
                "source_table",
            ],
            as_index=False,
        )
        .size()
        .rename(
            columns={
                "size": "exception_count"
            }
        )
        .sort_values(
            by=[
                "severity",
                "exception_count",
            ],
            ascending=[
                True,
                False,
            ],
        )
    )


def main() -> None:
    """Run all data-quality checks and save the results."""
    print("Loading datasets...")

    datasets = load_datasets()
    exceptions: list[dict[str, object]] = []

    check_duplicate_usage_ids(
        datasets["feature_usage"],
        exceptions,
    )

    check_usage_dates(
        datasets["feature_usage"],
        datasets["subscriptions"],
        exceptions,
    )

    check_churn_consistency(
        datasets["accounts"],
        datasets["churn_events"],
        exceptions,
    )

    check_subscription_flags(
        datasets["subscriptions"],
        exceptions,
    )

    check_subscription_dates(
        datasets["accounts"],
        datasets["subscriptions"],
        exceptions,
    )

    exceptions_dataframe = pd.DataFrame(exceptions)

    exceptions_path = (
        PROCESSED_DATA_DIR
        / "data_quality_exceptions.csv"
    )

    exceptions_dataframe.to_csv(
        exceptions_path,
        index=False,
    )

    summary_dataframe = create_summary(
        exceptions_dataframe
    )

    summary_path = (
        DOCUMENTATION_DIR
        / "06_data_quality_summary.csv"
    )

    summary_dataframe.to_csv(
        summary_path,
        index=False,
    )

    print(
        f"\nTotal exceptions created: "
        f"{len(exceptions_dataframe):,}"
    )

    print("\nData-quality summary:")
    print(
        summary_dataframe.to_string(
            index=False
        )
    )

    print(f"\n[CREATED] {exceptions_path}")
    print(f"[CREATED] {summary_path}")

    print(
        "\nData-quality exception process "
        "completed successfully."
    )


if __name__ == "__main__":
    main()
