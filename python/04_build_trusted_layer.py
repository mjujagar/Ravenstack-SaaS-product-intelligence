"""Build validated and trusted reporting datasets.

The raw source files remain unchanged. Data-quality flags are added to
the validated layer, while ambiguous records are excluded from the
trusted analytical layer.
"""

from pathlib import Path

import numpy as np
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
    """Convert common Boolean formats into True or False."""
    return (
        series.astype(str)
        .str.strip()
        .str.lower()
        .isin(["true", "1", "yes", "y"])
    )


def load_data() -> tuple[
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
]:
    """Load the source datasets required for this process."""
    accounts = pd.read_csv(
        RAW_DATA_DIR / "ravenstack_accounts.csv"
    )

    subscriptions = pd.read_csv(
        RAW_DATA_DIR / "ravenstack_subscriptions.csv"
    )

    feature_usage = pd.read_csv(
        RAW_DATA_DIR / "ravenstack_feature_usage.csv"
    )

    churn_events = pd.read_csv(
        RAW_DATA_DIR / "ravenstack_churn_events.csv"
    )

    accounts["signup_date"] = pd.to_datetime(
        accounts["signup_date"],
        errors="coerce",
    )

    subscriptions["start_date"] = pd.to_datetime(
        subscriptions["start_date"],
        errors="coerce",
    )

    subscriptions["end_date"] = pd.to_datetime(
        subscriptions["end_date"],
        errors="coerce",
    )

    feature_usage["usage_date"] = pd.to_datetime(
        feature_usage["usage_date"],
        errors="coerce",
    )

    churn_events["churn_date"] = pd.to_datetime(
        churn_events["churn_date"],
        errors="coerce",
    )

    return (
        accounts,
        subscriptions,
        feature_usage,
        churn_events,
    )


def create_validated_usage(
    feature_usage: pd.DataFrame,
    subscriptions: pd.DataFrame,
) -> pd.DataFrame:
    """Add subscription and quality information to usage records."""
    usage = feature_usage.copy()

    usage["source_row_number"] = range(
        1,
        len(usage) + 1,
    )

    usage["duplicate_usage_id_flag"] = (
        usage["usage_id"]
        .duplicated(keep=False)
    )

    validated_usage = usage.merge(
        subscriptions[
            [
                "subscription_id",
                "account_id",
                "start_date",
                "end_date",
            ]
        ],
        on="subscription_id",
        how="left",
        validate="many_to_one",
    )

    validated_usage[
        "usage_before_subscription_flag"
    ] = (
        validated_usage["usage_date"]
        < validated_usage["start_date"]
    )

    validated_usage[
        "usage_after_subscription_flag"
    ] = (
        validated_usage["end_date"].notna()
        & (
            validated_usage["usage_date"]
            > validated_usage["end_date"]
        )
    )

    validated_usage[
        "reporting_eligible_flag"
    ] = ~(
        validated_usage["duplicate_usage_id_flag"]
        | validated_usage[
            "usage_before_subscription_flag"
        ]
        | validated_usage[
            "usage_after_subscription_flag"
        ]
    )

    validated_usage["data_quality_status"] = np.select(
        [
            validated_usage[
                "duplicate_usage_id_flag"
            ],
            validated_usage[
                "usage_before_subscription_flag"
            ],
            validated_usage[
                "usage_after_subscription_flag"
            ],
        ],
        [
            "Duplicate usage ID",
            "Usage before subscription start",
            "Usage after subscription end",
        ],
        default="Valid",
    )

    return validated_usage


def create_churn_reconciliation(
    accounts: pd.DataFrame,
    churn_events: pd.DataFrame,
) -> pd.DataFrame:
    """Compare account churn flags with churn-event history."""
    churn = churn_events.copy()

    churn["is_reactivation_bool"] = convert_to_boolean(
        churn["is_reactivation"]
    )

    churn_summary = (
        churn.groupby(
            "account_id",
            as_index=False,
        )
        .agg(
            churn_event_count=(
                "churn_event_id",
                "count",
            ),
            latest_churn_date=(
                "churn_date",
                "max",
            ),
            reactivation_event_count=(
                "is_reactivation_bool",
                "sum",
            ),
        )
    )

    reconciliation = accounts.copy()

    reconciliation["source_churn_flag"] = (
        convert_to_boolean(
            reconciliation["churn_flag"]
        )
    )

    reconciliation = reconciliation.merge(
        churn_summary,
        on="account_id",
        how="left",
        validate="one_to_one",
    )

    reconciliation["churn_event_count"] = (
        reconciliation["churn_event_count"]
        .fillna(0)
        .astype(int)
    )

    reconciliation[
        "reactivation_event_count"
    ] = (
        reconciliation[
            "reactivation_event_count"
        ]
        .fillna(0)
        .astype(int)
    )

    reconciliation["has_churn_event_flag"] = (
        reconciliation["churn_event_count"] > 0
    )

    reconciliation[
        "churn_status_match_flag"
    ] = (
        reconciliation["source_churn_flag"]
        == reconciliation["has_churn_event_flag"]
    )

    return reconciliation


def create_summary(
    validated_usage: pd.DataFrame,
    trusted_usage: pd.DataFrame,
    churn_reconciliation: pd.DataFrame,
) -> pd.DataFrame:
    """Create key quality and trusted-layer metrics."""
    source_usage_rows = len(validated_usage)
    trusted_usage_rows = len(trusted_usage)

    summary_records = [
        {
            "metric": "Source feature usage rows",
            "value": source_usage_rows,
        },
        {
            "metric": "Rows affected by duplicate usage IDs",
            "value": int(
                validated_usage[
                    "duplicate_usage_id_flag"
                ].sum()
            ),
        },
        {
            "metric": "Usage rows before subscription start",
            "value": int(
                validated_usage[
                    "usage_before_subscription_flag"
                ].sum()
            ),
        },
        {
            "metric": "Usage rows after subscription end",
            "value": int(
                validated_usage[
                    "usage_after_subscription_flag"
                ].sum()
            ),
        },
        {
            "metric": "Trusted feature usage rows",
            "value": trusted_usage_rows,
        },
        {
            "metric": "Usage rows excluded from trusted layer",
            "value": source_usage_rows - trusted_usage_rows,
        },
        {
            "metric": "Accounts with churn-status mismatch",
            "value": int(
                (
                    ~churn_reconciliation[
                        "churn_status_match_flag"
                    ]
                ).sum()
            ),
        },
    ]

    return pd.DataFrame(summary_records)


def main() -> None:
    """Build and save the trusted reporting layer."""
    print("Loading source datasets...")

    (
        accounts,
        subscriptions,
        feature_usage,
        churn_events,
    ) = load_data()

    print("Validating feature-usage records...")

    validated_usage = create_validated_usage(
        feature_usage,
        subscriptions,
    )

    trusted_usage = validated_usage[
        validated_usage[
            "reporting_eligible_flag"
        ]
    ].copy()

    print("Reconciling account churn status...")

    churn_reconciliation = (
        create_churn_reconciliation(
            accounts,
            churn_events,
        )
    )

    validated_usage_path = (
        PROCESSED_DATA_DIR
        / "feature_usage_validated.csv"
    )

    trusted_usage_path = (
        PROCESSED_DATA_DIR
        / "trusted_feature_usage.csv"
    )

    churn_reconciliation_path = (
        PROCESSED_DATA_DIR
        / "account_churn_reconciliation.csv"
    )

    validated_usage.to_csv(
        validated_usage_path,
        index=False,
    )

    trusted_usage.to_csv(
        trusted_usage_path,
        index=False,
    )

    churn_reconciliation.to_csv(
        churn_reconciliation_path,
        index=False,
    )

    summary = create_summary(
        validated_usage,
        trusted_usage,
        churn_reconciliation,
    )

    summary_path = (
        DOCUMENTATION_DIR
        / "07_trusted_layer_summary.csv"
    )

    summary.to_csv(
        summary_path,
        index=False,
    )

    print("\nTrusted-layer summary:")
    print(summary.to_string(index=False))

    print(f"\n[CREATED] {validated_usage_path}")
    print(f"[CREATED] {trusted_usage_path}")
    print(f"[CREATED] {churn_reconciliation_path}")
    print(f"[CREATED] {summary_path}")

    print(
        "\nTrusted reporting layer created successfully."
    )


if __name__ == "__main__":
    main()
