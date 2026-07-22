"""Create account-product entitlements and adoption metrics.

Observed product usage is combined with synthetic product entitlements.
Synthetic enrichment is required because the source dataset does not
contain product-level commercial entitlements.

The script does not calculate true licence utilisation because the
source data does not contain individual product-user identifiers.
Instead, it calculates usage per licensed seat as an engagement proxy.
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

RANDOM_SEED = 42

PRODUCT_IDS = [
    "P001",
    "P002",
    "P003",
]

TARGET_PRODUCT_COUNT = {
    "Basic": 1,
    "Pro": 2,
    "Enterprise": 3,
}

PRODUCT_REVENUE_WEIGHTS = {
    "P001": 0.40,
    "P002": 0.35,
    "P003": 0.25,
}

PRODUCT_SEAT_FACTORS = {
    "P001": 0.60,
    "P002": 0.80,
    "P003": 1.00,
}


def convert_to_boolean(series: pd.Series) -> pd.Series:
    """Convert common Boolean representations to True or False."""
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
    """Load source and processed datasets."""
    accounts = pd.read_csv(
        RAW_DATA_DIR / "ravenstack_accounts.csv"
    )

    subscriptions = pd.read_csv(
        RAW_DATA_DIR / "ravenstack_subscriptions.csv"
    )

    products = pd.read_csv(
        PROCESSED_DATA_DIR / "products.csv"
    )

    trusted_usage = pd.read_csv(
        PROCESSED_DATA_DIR
        / "trusted_feature_usage_enriched.csv",
        low_memory=False,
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

    trusted_usage["usage_date"] = pd.to_datetime(
        trusted_usage["usage_date"],
        errors="coerce",
    )

    accounts["is_trial"] = convert_to_boolean(
        accounts["is_trial"]
    )

    accounts["churn_flag"] = convert_to_boolean(
        accounts["churn_flag"]
    )

    subscriptions["is_trial"] = convert_to_boolean(
        subscriptions["is_trial"]
    )

    subscriptions["churn_flag"] = convert_to_boolean(
        subscriptions["churn_flag"]
    )

    return (
        accounts,
        subscriptions,
        products,
        trusted_usage,
    )


def create_latest_subscription(
    subscriptions: pd.DataFrame,
) -> pd.DataFrame:
    """Return the latest subscription record for every account."""
    latest_subscription = (
        subscriptions
        .sort_values(
            by=[
                "account_id",
                "start_date",
                "subscription_id",
            ]
        )
        .groupby(
            "account_id",
            as_index=False,
        )
        .tail(1)
        [
            [
                "account_id",
                "plan_tier",
                "seats",
                "mrr_amount",
                "is_trial",
                "churn_flag",
            ]
        ]
        .rename(
            columns={
                "plan_tier": "current_plan_tier",
                "seats": "current_seats",
                "mrr_amount": "current_account_mrr",
                "is_trial": (
                    "current_subscription_trial_flag"
                ),
                "churn_flag": (
                    "current_subscription_churn_flag"
                ),
            }
        )
    )

    return latest_subscription


def create_usage_summary(
    trusted_usage: pd.DataFrame,
) -> pd.DataFrame:
    """Summarise trusted activity by account and product."""
    return (
        trusted_usage
        .groupby(
            [
                "account_id",
                "product_id",
            ],
            as_index=False,
        )
        .agg(
            first_usage_date=(
                "usage_date",
                "min",
            ),
            last_usage_date=(
                "usage_date",
                "max",
            ),
            trusted_usage_rows=(
                "usage_id",
                "count",
            ),
            total_usage_count=(
                "usage_count",
                "sum",
            ),
            total_usage_duration_seconds=(
                "usage_duration_secs",
                "sum",
            ),
            total_error_count=(
                "error_count",
                "sum",
            ),
            distinct_features_used=(
                "feature_id",
                "nunique",
            ),
        )
    )


def create_entitlements(
    accounts: pd.DataFrame,
    latest_subscription: pd.DataFrame,
    products: pd.DataFrame,
    usage_summary: pd.DataFrame,
    analysis_date: pd.Timestamp,
) -> pd.DataFrame:
    """Create deterministic account-product entitlements."""
    random_generator = np.random.default_rng(
        RANDOM_SEED
    )

    account_details = accounts.merge(
        latest_subscription,
        on="account_id",
        how="left",
        validate="one_to_one",
    )

    observed_products = (
        usage_summary
        .groupby("account_id")["product_id"]
        .apply(set)
        .to_dict()
    )

    product_lookup = (
        products
        .set_index("product_id")
        .to_dict("index")
    )

    records: list[dict[str, object]] = []

    for _, account in account_details.iterrows():
        account_id = account["account_id"]

        account_observed_products = set(
            observed_products.get(
                account_id,
                set(),
            )
        )

        current_plan = account["current_plan_tier"]

        if pd.isna(current_plan):
            current_plan = account["plan_tier"]

        if bool(account["is_trial"]):
            target_product_count = 1
        else:
            target_product_count = (
                TARGET_PRODUCT_COUNT.get(
                    current_plan,
                    1,
                )
            )

        required_product_count = max(
            target_product_count,
            len(account_observed_products),
        )

        entitled_products = set(
            account_observed_products
        )

        missing_products = [
            product_id
            for product_id in PRODUCT_IDS
            if product_id not in entitled_products
        ]

        number_to_add = (
            required_product_count
            - len(entitled_products)
        )

        if number_to_add > 0:
            selected_products = (
                random_generator.choice(
                    missing_products,
                    size=number_to_add,
                    replace=False,
                )
                .tolist()
            )

            entitled_products.update(
                selected_products
            )

        total_revenue_weight = sum(
            PRODUCT_REVENUE_WEIGHTS[product_id]
            for product_id in entitled_products
        )

        for product_id in sorted(entitled_products):
            product_usage = usage_summary[
                (
                    usage_summary["account_id"]
                    == account_id
                )
                & (
                    usage_summary["product_id"]
                    == product_id
                )
            ]

            if not product_usage.empty:
                first_usage_date = product_usage.iloc[
                    0
                ]["first_usage_date"]

                offset_days = int(
                    random_generator.integers(
                        0,
                        61,
                    )
                )

                entitlement_start_date = max(
                    account["signup_date"],
                    first_usage_date
                    - pd.Timedelta(
                        days=offset_days
                    ),
                )

                entitlement_basis = (
                    "Observed usage plus "
                    "synthetic entitlement"
                )

            else:
                available_days = max(
                    0,
                    (
                        analysis_date
                        - account["signup_date"]
                    ).days,
                )

                maximum_offset = min(
                    available_days,
                    365,
                )

                if maximum_offset > 0:
                    offset_days = int(
                        random_generator.integers(
                            0,
                            maximum_offset + 1,
                        )
                    )
                else:
                    offset_days = 0

                entitlement_start_date = (
                    account["signup_date"]
                    + pd.Timedelta(
                        days=offset_days
                    )
                )

                entitlement_basis = (
                    "Synthetic entitlement"
                )

            if bool(account["is_trial"]):
                entitlement_status = "Trial"
            elif bool(account["churn_flag"]):
                entitlement_status = "Churned"
            else:
                entitlement_status = "Active"

            base_seats = account["current_seats"]

            if pd.isna(base_seats):
                base_seats = account["seats"]

            licensed_seats = max(
                1,
                int(
                    round(
                        float(base_seats)
                        * PRODUCT_SEAT_FACTORS[
                            product_id
                        ]
                    )
                ),
            )

            account_mrr = account[
                "current_account_mrr"
            ]

            if pd.isna(account_mrr):
                account_mrr = 0

            if entitlement_status in [
                "Trial",
                "Churned",
            ]:
                product_mrr = 0.0
            else:
                product_mrr = round(
                    float(account_mrr)
                    * PRODUCT_REVENUE_WEIGHTS[
                        product_id
                    ]
                    / total_revenue_weight,
                    2,
                )

            records.append(
                {
                    "account_id": account_id,
                    "product_id": product_id,
                    "product_name": (
                        product_lookup[
                            product_id
                        ]["product_name"]
                    ),
                    "product_category": (
                        product_lookup[
                            product_id
                        ]["product_category"]
                    ),
                    "entitlement_start_date": (
                        entitlement_start_date.date()
                    ),
                    "licensed_seats": licensed_seats,
                    "product_mrr": product_mrr,
                    "entitlement_status": (
                        entitlement_status
                    ),
                    "entitlement_basis": (
                        entitlement_basis
                    ),
                    "synthetic_enrichment_flag": True,
                }
            )

    return pd.DataFrame(records)


def create_adoption_table(
    entitlements: pd.DataFrame,
    usage_summary: pd.DataFrame,
    analysis_date: pd.Timestamp,
) -> tuple[pd.DataFrame, float, float]:
    """Combine entitlements with trusted product activity."""
    adoption = entitlements.merge(
        usage_summary,
        on=[
            "account_id",
            "product_id",
        ],
        how="left",
        validate="one_to_one",
    )

    numeric_columns = [
        "trusted_usage_rows",
        "total_usage_count",
        "total_usage_duration_seconds",
        "total_error_count",
        "distinct_features_used",
    ]

    for column_name in numeric_columns:
        adoption[column_name] = (
            adoption[column_name]
            .fillna(0)
            .astype(int)
        )

    adoption["has_trusted_usage_flag"] = (
        adoption["trusted_usage_rows"] > 0
    )

    adoption["usage_per_licensed_seat"] = (
        adoption["total_usage_count"]
        / adoption["licensed_seats"]
    ).round(2)

    adoption["error_rate_percentage"] = np.where(
        adoption["total_usage_count"] > 0,
        (
            adoption["total_error_count"]
            / adoption["total_usage_count"]
            * 100
        ),
        0,
    ).round(2)

    adoption["days_since_last_usage"] = (
        analysis_date
        - adoption["last_usage_date"]
    ).dt.days.astype("Int64")

    adoption["active_last_30_days_flag"] = (
        adoption["days_since_last_usage"]
        .le(30)
        .fillna(False)
    )

    adoption["active_last_90_days_flag"] = (
        adoption["days_since_last_usage"]
        .le(90)
        .fillna(False)
    )

    used_entitlements = adoption[
        adoption["has_trusted_usage_flag"]
    ]

    lower_threshold = float(
        used_entitlements[
            "usage_per_licensed_seat"
        ].quantile(0.25)
    )

    upper_threshold = float(
        used_entitlements[
            "usage_per_licensed_seat"
        ].quantile(0.75)
    )

    def classify_adoption(
        row: pd.Series,
    ) -> str:
        """Assign an adoption category to one entitlement."""
        if not row["has_trusted_usage_flag"]:
            return "Purchased - No Trusted Usage"

        if row["days_since_last_usage"] > 90:
            return "Dormant"

        if (
            row["usage_per_licensed_seat"]
            <= lower_threshold
        ):
            return "Low Engagement"

        if (
            row["usage_per_licensed_seat"]
            < upper_threshold
        ):
            return "Moderate Engagement"

        return "High Engagement"

    adoption["adoption_status"] = adoption.apply(
        classify_adoption,
        axis=1,
    )

    adoption["underutilised_flag"] = (
        adoption["adoption_status"]
        .isin(
            [
                "Purchased - No Trusted Usage",
                "Dormant",
                "Low Engagement",
            ]
        )
    )

    adoption["analysis_date"] = (
        analysis_date.date()
    )

    return (
        adoption,
        lower_threshold,
        upper_threshold,
    )


def create_summary(
    adoption: pd.DataFrame,
) -> pd.DataFrame:
    """Summarise entitlement and adoption performance by product."""
    return (
        adoption
        .groupby(
            [
                "product_id",
                "product_name",
            ],
            as_index=False,
        )
        .agg(
            entitled_accounts=(
                "account_id",
                "nunique",
            ),
            total_licensed_seats=(
                "licensed_seats",
                "sum",
            ),
            product_mrr=(
                "product_mrr",
                "sum",
            ),
            accounts_with_usage=(
                "has_trusted_usage_flag",
                "sum",
            ),
            accounts_active_last_30_days=(
                "active_last_30_days_flag",
                "sum",
            ),
            underutilised_accounts=(
                "underutilised_flag",
                "sum",
            ),
            total_usage_count=(
                "total_usage_count",
                "sum",
            ),
            total_errors=(
                "total_error_count",
                "sum",
            ),
        )
    )


def main() -> None:
    """Create and save entitlement and adoption datasets."""
    print("Loading source and trusted datasets...")

    (
        accounts,
        subscriptions,
        products,
        trusted_usage,
    ) = load_data()

    analysis_date = trusted_usage[
        "usage_date"
    ].max()

    print(
        f"Analysis date: "
        f"{analysis_date.date()}"
    )

    latest_subscription = (
        create_latest_subscription(
            subscriptions
        )
    )

    usage_summary = create_usage_summary(
        trusted_usage
    )

    print("Creating account-product entitlements...")

    entitlements = create_entitlements(
        accounts=accounts,
        latest_subscription=latest_subscription,
        products=products,
        usage_summary=usage_summary,
        analysis_date=analysis_date,
    )

    print("Calculating product adoption metrics...")

    (
        adoption,
        lower_threshold,
        upper_threshold,
    ) = create_adoption_table(
        entitlements=entitlements,
        usage_summary=usage_summary,
        analysis_date=analysis_date,
    )

    summary = create_summary(adoption)

    entitlements_path = (
        PROCESSED_DATA_DIR
        / "account_product_entitlements.csv"
    )

    adoption_path = (
        PROCESSED_DATA_DIR
        / "account_product_adoption.csv"
    )

    summary_path = (
        DOCUMENTATION_DIR
        / "09_entitlement_adoption_summary.csv"
    )

    entitlements.to_csv(
        entitlements_path,
        index=False,
    )

    adoption.to_csv(
        adoption_path,
        index=False,
    )

    summary.to_csv(
        summary_path,
        index=False,
    )

    print("\nValidation summary:")
    print(
        f"Accounts covered: "
        f"{entitlements['account_id'].nunique():,}"
    )
    print(
        f"Account-product entitlements: "
        f"{len(entitlements):,}"
    )
    print(
        "Purchased products with no trusted usage: "
        f"{(
            adoption['adoption_status']
            == 'Purchased - No Trusted Usage'
        ).sum():,}"
    )
    print(
        f"Low-engagement threshold: "
        f"{lower_threshold:.2f}"
    )
    print(
        f"High-engagement threshold: "
        f"{upper_threshold:.2f}"
    )

    print("\nProduct summary:")
    print(summary.to_string(index=False))

    print(f"\n[CREATED] {entitlements_path}")
    print(f"[CREATED] {adoption_path}")
    print(f"[CREATED] {summary_path}")

    print(
        "\nEntitlement and product-adoption "
        "enrichment completed successfully."
    )


if __name__ == "__main__":
    main()
