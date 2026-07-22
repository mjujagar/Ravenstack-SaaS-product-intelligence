""" """
"""Create product and feature mappings for the SaaS analytics project.

The source dataset contains generic feature names such as feature_1.
This script assigns each feature to one fictional SaaS product and
creates enriched feature-usage datasets.
"""

from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]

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


PRODUCTS = [
    {
        "product_id": "P001",
        "product_name": "PlanCore",
        "product_category": "Strategic Portfolio Planning",
        "product_description": (
            "Supports strategic planning, investment prioritisation, "
            "portfolio governance and executive reporting."
        ),
    },
    {
        "product_id": "P002",
        "product_name": "ResourceFlow",
        "product_category": "Resource and Capacity Management",
        "product_description": (
            "Supports resource allocation, capacity planning, "
            "workforce forecasting and utilisation management."
        ),
    },
    {
        "product_id": "P003",
        "product_name": "WorkSync",
        "product_category": "Collaborative Work Management",
        "product_description": (
            "Supports team collaboration, task delivery, workflow "
            "automation and project execution."
        ),
    },
]


FEATURES = [
    ("feature_1", "F001", "P001", "Portfolio Dashboard", "Portfolio Visibility"),
    ("feature_2", "F002", "P001", "Strategic Objectives", "Strategy Alignment"),
    ("feature_3", "F003", "P001", "Initiative Scoring", "Prioritisation"),
    ("feature_4", "F004", "P001", "Scenario Planning", "Planning"),
    ("feature_5", "F005", "P001", "Roadmap Builder", "Roadmapping"),
    ("feature_6", "F006", "P001", "Investment Prioritisation", "Prioritisation"),
    ("feature_7", "F007", "P001", "Dependency Mapping", "Governance"),
    ("feature_8", "F008", "P001", "Benefit Tracking", "Value Management"),
    ("feature_9", "F009", "P001", "Risk Register", "Risk Management"),
    ("feature_10", "F010", "P001", "Portfolio Forecasting", "Forecasting"),
    ("feature_11", "F011", "P001", "KPI Alignment", "Performance Management"),
    ("feature_12", "F012", "P001", "Demand Intake", "Demand Management"),
    ("feature_13", "F013", "P001", "Stage Gate Review", "Governance"),
    ("feature_14", "F014", "P001", "Executive Reporting", "Reporting"),

    ("feature_15", "F015", "P002", "Capacity Planning", "Capacity Management"),
    ("feature_16", "F016", "P002", "Resource Allocation", "Resource Management"),
    ("feature_17", "F017", "P002", "Skills Matrix", "Skills Management"),
    ("feature_18", "F018", "P002", "Utilisation Forecast", "Forecasting"),
    ("feature_19", "F019", "P002", "Timesheet Tracking", "Time Management"),
    ("feature_20", "F020", "P002", "Availability Calendar", "Capacity Management"),
    ("feature_21", "F021", "P002", "Role Demand Planning", "Demand Management"),
    ("feature_22", "F022", "P002", "Contractor Management", "Workforce Management"),
    ("feature_23", "F023", "P002", "Cost Rate Management", "Financial Management"),
    ("feature_24", "F024", "P002", "Team Load Balancing", "Resource Management"),
    ("feature_25", "F025", "P002", "Resource Requests", "Resource Management"),
    ("feature_26", "F026", "P002", "Capacity Heatmap", "Capacity Management"),
    ("feature_27", "F027", "P002", "Workforce Scenarios", "Planning"),

    ("feature_28", "F028", "P003", "Project Workspace", "Work Management"),
    ("feature_29", "F029", "P003", "Task Board", "Task Management"),
    ("feature_30", "F030", "P003", "Sprint Planning", "Agile Delivery"),
    ("feature_31", "F031", "P003", "Kanban Board", "Agile Delivery"),
    ("feature_32", "F032", "P003", "Team Collaboration", "Collaboration"),
    ("feature_33", "F033", "P003", "File Sharing", "Collaboration"),
    ("feature_34", "F034", "P003", "Notifications", "Engagement"),
    ("feature_35", "F035", "P003", "Workflow Automation", "Automation"),
    ("feature_36", "F036", "P003", "Status Reporting", "Reporting"),
    ("feature_37", "F037", "P003", "Milestone Tracking", "Project Tracking"),
    ("feature_38", "F038", "P003", "Calendar Sync", "Integration"),
    ("feature_39", "F039", "P003", "Comments and Mentions", "Collaboration"),
    ("feature_40", "F040", "P003", "Mobile Updates", "Mobile Experience"),
]


def create_product_table() -> pd.DataFrame:
    """Create the three-product reference table."""
    return pd.DataFrame(PRODUCTS)


def create_feature_catalog(
    products: pd.DataFrame,
) -> pd.DataFrame:
    """Create the feature catalogue and attach product details."""
    feature_catalog = pd.DataFrame(
        FEATURES,
        columns=[
            "source_feature_name",
            "feature_id",
            "product_id",
            "feature_display_name",
            "feature_category",
        ],
    )

    feature_catalog = feature_catalog.merge(
        products[
            [
                "product_id",
                "product_name",
                "product_category",
            ]
        ],
        on="product_id",
        how="left",
        validate="many_to_one",
    )

    return feature_catalog


def enrich_usage_dataset(
    usage: pd.DataFrame,
    feature_catalog: pd.DataFrame,
) -> pd.DataFrame:
    """Add product and meaningful feature information to usage data."""
    enriched = usage.merge(
        feature_catalog,
        left_on="feature_name",
        right_on="source_feature_name",
        how="left",
        validate="many_to_one",
    )

    missing_mapping_count = int(
        enriched["feature_id"].isna().sum()
    )

    if missing_mapping_count > 0:
        missing_features = (
            enriched.loc[
                enriched["feature_id"].isna(),
                "feature_name",
            ]
            .drop_duplicates()
            .tolist()
        )

        raise ValueError(
            "Some source features were not mapped: "
            f"{missing_features}"
        )

    return enriched


def create_product_summary(
    trusted_usage: pd.DataFrame,
) -> pd.DataFrame:
    """Summarise trusted activity by product."""
    summary = (
        trusted_usage.groupby(
            [
                "product_id",
                "product_name",
                "product_category",
            ],
            as_index=False,
        )
        .agg(
            trusted_usage_rows=(
                "usage_id",
                "count",
            ),
            distinct_subscriptions=(
                "subscription_id",
                "nunique",
            ),
            distinct_accounts=(
                "account_id",
                "nunique",
            ),
            distinct_features=(
                "feature_id",
                "nunique",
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
        )
    )

    summary["usage_duration_hours"] = (
        summary["total_usage_duration_seconds"]
        / 3600
    ).round(2)

    summary["average_errors_per_usage_row"] = (
        summary["total_error_count"]
        / summary["trusted_usage_rows"]
    ).round(3)

    return summary


def main() -> None:
    """Create product mappings and enriched usage datasets."""
    print("Loading validated and trusted usage data...")

    validated_usage = pd.read_csv(
        PROCESSED_DATA_DIR
        / "feature_usage_validated.csv",
        low_memory=False,
    )

    trusted_usage = pd.read_csv(
        PROCESSED_DATA_DIR
        / "trusted_feature_usage.csv",
        low_memory=False,
    )

    products = create_product_table()

    feature_catalog = create_feature_catalog(
        products
    )

    source_feature_count = int(
        validated_usage["feature_name"].nunique()
    )

    mapped_feature_count = int(
        feature_catalog[
            "source_feature_name"
        ].nunique()
    )

    if source_feature_count != mapped_feature_count:
        raise ValueError(
            "Feature-count mismatch. "
            f"Source has {source_feature_count} features, "
            f"mapping has {mapped_feature_count}."
        )

    validated_enriched = enrich_usage_dataset(
        validated_usage,
        feature_catalog,
    )

    trusted_enriched = enrich_usage_dataset(
        trusted_usage,
        feature_catalog,
    )

    products_path = (
        PROCESSED_DATA_DIR
        / "products.csv"
    )

    feature_catalog_path = (
        PROCESSED_DATA_DIR
        / "feature_catalog.csv"
    )

    validated_path = (
        PROCESSED_DATA_DIR
        / "feature_usage_validated_enriched.csv"
    )

    trusted_path = (
        PROCESSED_DATA_DIR
        / "trusted_feature_usage_enriched.csv"
    )

    summary_path = (
        DOCUMENTATION_DIR
        / "08_product_usage_summary.csv"
    )

    products.to_csv(
        products_path,
        index=False,
    )

    feature_catalog.to_csv(
        feature_catalog_path,
        index=False,
    )

    validated_enriched.to_csv(
        validated_path,
        index=False,
    )

    trusted_enriched.to_csv(
        trusted_path,
        index=False,
    )

    product_summary = create_product_summary(
        trusted_enriched
    )

    product_summary.to_csv(
        summary_path,
        index=False,
    )

    print("\nProduct mapping validation:")
    print(f"Source features: {source_feature_count}")
    print(f"Mapped features: {mapped_feature_count}")
    print(
        "Unmapped trusted rows: "
        f"{trusted_enriched['feature_id'].isna().sum()}"
    )

    print("\nTrusted product-usage summary:")
    print(
        product_summary.to_string(
            index=False
        )
    )

    print(f"\n[CREATED] {products_path}")
    print(f"[CREATED] {feature_catalog_path}")
    print(f"[CREATED] {validated_path}")
    print(f"[CREATED] {trusted_path}")
    print(f"[CREATED] {summary_path}")

    print(
        "\nProduct and feature enrichment "
        "completed successfully."
    )


if __name__ == "__main__":
    main()
