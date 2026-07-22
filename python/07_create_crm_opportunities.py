"""Create Salesforce-style CRM opportunities and expansion analytics.

The opportunity data is synthetic and designed for portfolio analysis.
Existing product usage, account value, customer size, plan tier and
product adoption are used to calculate a transparent expansion score.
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

PROCESSED_DATA_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

DOCUMENTATION_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


RANDOM_SEED = 42


ADOPTION_WEIGHTS = {
    "High Engagement": 1.00,
    "Moderate Engagement": 0.75,
    "Low Engagement": 0.35,
    "Dormant": 0.15,
    "Purchased - No Trusted Usage": 0.00,
}


PLAN_BONUSES = {
    "Enterprise": 10,
    "Pro": 6,
    "Basic": 3,
}


PRODUCT_MONTHLY_PRICE_PER_SEAT = {
    "P001": 55.0,
    "P002": 45.0,
    "P003": 30.0,
}


PRODUCT_INDUSTRY_AFFINITY = {
    "P001": {
        "FinTech": 15,
        "HealthTech": 12,
        "Cybersecurity": 10,
        "EdTech": 8,
        "DevTools": 7,
    },
    "P002": {
        "EdTech": 15,
        "HealthTech": 13,
        "FinTech": 10,
        "Cybersecurity": 9,
        "DevTools": 8,
    },
    "P003": {
        "DevTools": 15,
        "Cybersecurity": 13,
        "EdTech": 11,
        "FinTech": 8,
        "HealthTech": 8,
    },
}


SALES_OWNERS = [
    "Aarav Sharma",
    "Ananya Iyer",
    "Rohan Mehta",
    "Priya Nair",
    "Vikram Singh",
]


STAGE_DETAILS = {
    "Prospecting": 10,
    "Qualification": 30,
    "Needs Analysis": 50,
    "Proposal/Price Quote": 70,
}


def convert_to_boolean(
    series: pd.Series,
) -> pd.Series:
    """Convert common Boolean representations to True or False."""
    return (
        series.astype(str)
        .str.strip()
        .str.lower()
        .isin(
            [
                "true",
                "1",
                "yes",
                "y",
            ]
        )
    )


def load_data() -> tuple[
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
]:
    """Load accounts, products and product-adoption datasets."""
    accounts = pd.read_csv(
        RAW_DATA_DIR
        / "ravenstack_accounts.csv"
    )

    products = pd.read_csv(
        PROCESSED_DATA_DIR
        / "products.csv"
    )

    adoption = pd.read_csv(
        PROCESSED_DATA_DIR
        / "account_product_adoption.csv",
        low_memory=False,
    )

    accounts["signup_date"] = pd.to_datetime(
        accounts["signup_date"],
        errors="coerce",
    )

    accounts["is_trial"] = convert_to_boolean(
        accounts["is_trial"]
    )

    accounts["churn_flag"] = convert_to_boolean(
        accounts["churn_flag"]
    )

    adoption["active_last_90_days_flag"] = (
        convert_to_boolean(
            adoption[
                "active_last_90_days_flag"
            ]
        )
    )

    adoption["underutilised_flag"] = (
        convert_to_boolean(
            adoption[
                "underutilised_flag"
            ]
        )
    )

    adoption["analysis_date"] = pd.to_datetime(
        adoption["analysis_date"],
        errors="coerce",
    )

    return (
        accounts,
        products,
        adoption,
    )


def create_account_summary(
    accounts: pd.DataFrame,
    adoption: pd.DataFrame,
) -> pd.DataFrame:
    """Create one commercial and adoption summary row per account."""
    adoption = adoption.copy()

    adoption["adoption_weight"] = (
        adoption["adoption_status"]
        .map(ADOPTION_WEIGHTS)
        .fillna(0)
    )

    product_lists = (
        adoption.groupby(
            "account_id"
        )["product_id"]
        .apply(
            lambda values: sorted(
                set(values)
            )
        )
        .rename("current_product_list")
        .reset_index()
    )

    summary = (
        adoption.groupby(
            "account_id",
            as_index=False,
        )
        .agg(
            current_product_count=(
                "product_id",
                "nunique",
            ),
            total_product_mrr=(
                "product_mrr",
                "sum",
            ),
            total_licensed_seats=(
                "licensed_seats",
                "sum",
            ),
            total_usage_count=(
                "total_usage_count",
                "sum",
            ),
            active_product_count=(
                "active_last_90_days_flag",
                "sum",
            ),
            underutilised_product_count=(
                "underutilised_flag",
                "sum",
            ),
            average_adoption_weight=(
                "adoption_weight",
                "mean",
            ),
        )
    )

    summary = summary.merge(
        product_lists,
        on="account_id",
        how="left",
        validate="one_to_one",
    )

    summary["underutilised_ratio"] = (
        summary[
            "underutilised_product_count"
        ]
        / summary["current_product_count"]
    ).round(3)

    summary = accounts.merge(
        summary,
        on="account_id",
        how="left",
        validate="one_to_one",
    )

    summary["current_product_count"] = (
        summary["current_product_count"]
        .fillna(0)
        .astype(int)
    )

    summary["total_product_mrr"] = (
        summary["total_product_mrr"]
        .fillna(0)
    )

    summary["total_licensed_seats"] = (
        summary["total_licensed_seats"]
        .fillna(0)
        .astype(int)
    )

    summary["total_usage_count"] = (
        summary["total_usage_count"]
        .fillna(0)
        .astype(int)
    )

    summary["active_product_count"] = (
        summary["active_product_count"]
        .fillna(0)
        .astype(int)
    )

    summary[
        "underutilised_product_count"
    ] = (
        summary[
            "underutilised_product_count"
        ]
        .fillna(0)
        .astype(int)
    )

    summary["average_adoption_weight"] = (
        summary["average_adoption_weight"]
        .fillna(0)
    )

    summary["underutilised_ratio"] = (
        summary["underutilised_ratio"]
        .fillna(0)
    )

    summary["current_product_list"] = (
        summary["current_product_list"]
        .apply(
            lambda value: (
                value
                if isinstance(value, list)
                else []
            )
        )
    )

    summary["mrr_percentile"] = (
        summary["total_product_mrr"]
        .rank(
            pct=True,
            method="average",
        )
    )

    summary["seat_percentile"] = (
        summary["seats"]
        .rank(
            pct=True,
            method="average",
        )
    )

    return summary


def calculate_account_score(
    account_summary: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate an account-level commercial readiness score."""
    scored = account_summary.copy()

    scored["adoption_component"] = (
        scored["average_adoption_weight"]
        * 40
    )

    scored["revenue_component"] = (
        scored["mrr_percentile"]
        * 20
    )

    scored["customer_size_component"] = (
        scored["seat_percentile"]
        * 15
    )

    scored["plan_component"] = (
        scored["plan_tier"]
        .map(PLAN_BONUSES)
        .fillna(0)
    )

    scored["portfolio_component"] = np.select(
        [
            scored["current_product_count"] == 2,
            scored["current_product_count"] == 1,
        ],
        [
            10,
            5,
        ],
        default=0,
    )

    scored["recent_activity_component"] = np.where(
        scored["active_product_count"] > 0,
        5,
        0,
    )

    scored["underutilisation_penalty"] = (
        scored["underutilised_ratio"]
        * 15
    )

    scored["account_readiness_score"] = (
        scored["adoption_component"]
        + scored["revenue_component"]
        + scored["customer_size_component"]
        + scored["plan_component"]
        + scored["portfolio_component"]
        + scored["recent_activity_component"]
        - scored["underutilisation_penalty"]
    ).clip(
        lower=0,
        upper=100,
    ).round(2)

    return scored


def create_candidate_pairs(
    account_summary: pd.DataFrame,
    products: pd.DataFrame,
) -> pd.DataFrame:
    """Create missing-product expansion candidates."""
    product_lookup = (
        products.set_index(
            "product_id"
        )
        .to_dict("index")
    )

    all_product_ids = set(
        products["product_id"]
    )

    records: list[dict[str, object]] = []

    eligible_accounts = account_summary[
        (~account_summary["is_trial"])
        & (~account_summary["churn_flag"])
        & (
            account_summary[
                "current_product_count"
            ] < len(all_product_ids)
        )
    ]

    for _, account in eligible_accounts.iterrows():
        current_products = set(
            account["current_product_list"]
        )

        missing_products = sorted(
            all_product_ids
            - current_products
        )

        for target_product_id in missing_products:
            industry_affinity = (
                PRODUCT_INDUSTRY_AFFINITY
                .get(
                    target_product_id,
                    {},
                )
                .get(
                    account["industry"],
                    5,
                )
            )

            if (
                account["current_product_count"]
                == 2
            ):
                adjacency_bonus = 8
            elif (
                account["current_product_count"]
                == 1
            ):
                adjacency_bonus = 4
            else:
                adjacency_bonus = 0

            target_product_fit_score = min(
                20,
                industry_affinity
                + adjacency_bonus,
            )

            expansion_score = min(
                100,
                (
                    account[
                        "account_readiness_score"
                    ]
                    * 0.85
                )
                + target_product_fit_score,
            )

            expansion_score = round(
                expansion_score,
                2,
            )

            if expansion_score >= 75:
                priority_band = "High"
            elif expansion_score >= 60:
                priority_band = "Medium"
            else:
                priority_band = "Low"

            records.append(
                {
                    "account_id": account[
                        "account_id"
                    ],
                    "account_name": account[
                        "account_name"
                    ],
                    "industry": account[
                        "industry"
                    ],
                    "country": account[
                        "country"
                    ],
                    "plan_tier": account[
                        "plan_tier"
                    ],
                    "account_seats": int(
                        account["seats"]
                    ),
                    "current_product_count": int(
                        account[
                            "current_product_count"
                        ]
                    ),
                    "current_products": ", ".join(
                        current_products
                    ),
                    "total_product_mrr": round(
                        float(
                            account[
                                "total_product_mrr"
                            ]
                        ),
                        2,
                    ),
                    "active_product_count": int(
                        account[
                            "active_product_count"
                        ]
                    ),
                    "underutilised_product_count": int(
                        account[
                            "underutilised_product_count"
                        ]
                    ),
                    "average_adoption_weight": round(
                        float(
                            account[
                                "average_adoption_weight"
                            ]
                        ),
                        3,
                    ),
                    "target_product_id": (
                        target_product_id
                    ),
                    "target_product_name": (
                        product_lookup[
                            target_product_id
                        ]["product_name"]
                    ),
                    "target_product_category": (
                        product_lookup[
                            target_product_id
                        ]["product_category"]
                    ),
                    "account_readiness_score": (
                        account[
                            "account_readiness_score"
                        ]
                    ),
                    "target_product_fit_score": (
                        target_product_fit_score
                    ),
                    "expansion_score": (
                        expansion_score
                    ),
                    "priority_band": (
                        priority_band
                    ),
                    "recommendation_reason": (
                        "Expansion recommendation based "
                        "on existing product adoption, "
                        "commercial value, account size, "
                        "recent activity and industry fit."
                    ),
                    "synthetic_enrichment_flag": True,
                }
            )

    candidates = pd.DataFrame(records)

    if candidates.empty:
        raise ValueError(
            "No expansion candidates were created."
        )

    return candidates.sort_values(
        by=[
            "expansion_score",
            "total_product_mrr",
        ],
        ascending=[
            False,
            False,
        ],
    )


def select_opportunity_stage(
    expansion_score: float,
) -> str:
    """Assign an opportunity stage using the expansion score."""
    if expansion_score >= 85:
        return "Proposal/Price Quote"

    if expansion_score >= 75:
        return "Needs Analysis"

    if expansion_score >= 65:
        return "Qualification"

    return "Prospecting"


def create_crm_opportunities(
    candidates: pd.DataFrame,
    analysis_date: pd.Timestamp,
) -> pd.DataFrame:
    """Create one Salesforce-style opportunity per selected account."""
    random_generator = np.random.default_rng(
        RANDOM_SEED
    )

    eligible_candidates = candidates[
        candidates["expansion_score"] >= 60
    ].copy()

    top_candidate_per_account = (
        eligible_candidates
        .sort_values(
            by=[
                "account_id",
                "expansion_score",
                "total_product_mrr",
            ],
            ascending=[
                True,
                False,
                False,
            ],
        )
        .groupby(
            "account_id",
            as_index=False,
        )
        .head(1)
        .reset_index(drop=True)
    )

    opportunity_records: list[
        dict[str, object]
    ] = []

    for row_number, row in (
        top_candidate_per_account.iterrows()
    ):
        stage = select_opportunity_stage(
            float(row["expansion_score"])
        )

        probability_percentage = (
            STAGE_DETAILS[stage]
        )

        price_per_seat = (
            PRODUCT_MONTHLY_PRICE_PER_SEAT[
                row["target_product_id"]
            ]
        )

        plan_discount = {
            "Enterprise": 0.85,
            "Pro": 0.95,
            "Basic": 1.00,
        }.get(
            row["plan_tier"],
            1.00,
        )

        opportunity_value = round(
            max(
                1200,
                (
                    float(
                        row["account_seats"]
                    )
                    * price_per_seat
                    * 12
                    * plan_discount
                ),
            ),
            2,
        )

        weighted_pipeline_value = round(
            opportunity_value
            * probability_percentage
            / 100,
            2,
        )

        stage_created_days = {
            "Proposal/Price Quote": 15,
            "Needs Analysis": 30,
            "Qualification": 45,
            "Prospecting": 60,
        }[stage]

        expected_close_days = {
            "Proposal/Price Quote": 30,
            "Needs Analysis": 60,
            "Qualification": 90,
            "Prospecting": 120,
        }[stage]

        created_date = (
            analysis_date
            - pd.Timedelta(
                days=stage_created_days
            )
        )

        expected_close_date = (
            analysis_date
            + pd.Timedelta(
                days=expected_close_days
            )
        )

        sales_owner = random_generator.choice(
            SALES_OWNERS
        )

        opportunity_records.append(
            {
                "opportunity_id": (
                    f"OPP-{row_number + 1:04d}"
                ),
                "account_id": row[
                    "account_id"
                ],
                "account_name": row[
                    "account_name"
                ],
                "target_product_id": row[
                    "target_product_id"
                ],
                "target_product_name": row[
                    "target_product_name"
                ],
                "opportunity_type": (
                    "Cross-Sell"
                ),
                "opportunity_stage": stage,
                "stage_probability_percentage": (
                    probability_percentage
                ),
                "opportunity_value": (
                    opportunity_value
                ),
                "weighted_pipeline_value": (
                    weighted_pipeline_value
                ),
                "created_date": (
                    created_date.date()
                ),
                "expected_close_date": (
                    expected_close_date.date()
                ),
                "sales_owner": sales_owner,
                "opportunity_source": (
                    "Product Usage Signal"
                ),
                "expansion_score": row[
                    "expansion_score"
                ],
                "priority_band": row[
                    "priority_band"
                ],
                "synthetic_enrichment_flag": True,
            }
        )

    return pd.DataFrame(
        opportunity_records
    )


def create_summary(
    candidates: pd.DataFrame,
    opportunities: pd.DataFrame,
) -> pd.DataFrame:
    """Create a product-level commercial pipeline summary."""
    candidate_summary = (
        candidates.groupby(
            [
                "target_product_id",
                "target_product_name",
            ],
            as_index=False,
        )
        .agg(
            candidate_accounts=(
                "account_id",
                "nunique",
            ),
            high_priority_candidates=(
                "priority_band",
                lambda values: int(
                    (
                        values == "High"
                    ).sum()
                ),
            ),
            average_expansion_score=(
                "expansion_score",
                "mean",
            ),
        )
    )

    opportunity_summary = (
        opportunities.groupby(
            [
                "target_product_id",
                "target_product_name",
            ],
            as_index=False,
        )
        .agg(
            crm_opportunities=(
                "opportunity_id",
                "count",
            ),
            total_pipeline_value=(
                "opportunity_value",
                "sum",
            ),
            weighted_pipeline_value=(
                "weighted_pipeline_value",
                "sum",
            ),
        )
    )

    summary = candidate_summary.merge(
        opportunity_summary,
        on=[
            "target_product_id",
            "target_product_name",
        ],
        how="left",
        validate="one_to_one",
    )

    numeric_columns = [
        "crm_opportunities",
        "total_pipeline_value",
        "weighted_pipeline_value",
    ]

    for column_name in numeric_columns:
        summary[column_name] = (
            summary[column_name]
            .fillna(0)
        )

    summary[
        "average_expansion_score"
    ] = (
        summary[
            "average_expansion_score"
        ]
        .round(2)
    )

    summary[
        "total_pipeline_value"
    ] = (
        summary[
            "total_pipeline_value"
        ]
        .round(2)
    )

    summary[
        "weighted_pipeline_value"
    ] = (
        summary[
            "weighted_pipeline_value"
        ]
        .round(2)
    )

    return summary


def validate_outputs(
    candidates: pd.DataFrame,
    opportunities: pd.DataFrame,
    adoption: pd.DataFrame,
) -> None:
    """Validate that opportunities do not target owned products."""
    owned_pairs = set(
        zip(
            adoption["account_id"],
            adoption["product_id"],
        )
    )

    invalid_candidate_pairs = [
        (
            row["account_id"],
            row["target_product_id"],
        )
        for _, row in candidates.iterrows()
        if (
            row["account_id"],
            row["target_product_id"],
        )
        in owned_pairs
    ]

    if invalid_candidate_pairs:
        raise ValueError(
            "Expansion candidates include "
            "already-entitled products."
        )

    if opportunities[
        "opportunity_id"
    ].duplicated().any():
        raise ValueError(
            "Duplicate opportunity IDs detected."
        )

    invalid_scores = opportunities[
        ~opportunities[
            "expansion_score"
        ].between(
            0,
            100,
        )
    ]

    if not invalid_scores.empty:
        raise ValueError(
            "Opportunity expansion scores "
            "must be between 0 and 100."
        )


def main() -> None:
    """Create expansion candidates and CRM opportunities."""
    print(
        "Loading account, product and "
        "adoption data..."
    )

    (
        accounts,
        products,
        adoption,
    ) = load_data()

    analysis_date = (
        adoption["analysis_date"]
        .dropna()
        .max()
    )

    if pd.isna(analysis_date):
        raise ValueError(
            "The adoption dataset does not "
            "contain a valid analysis date."
        )

    print(
        f"Analysis date: "
        f"{analysis_date.date()}"
    )

    account_summary = (
        create_account_summary(
            accounts,
            adoption,
        )
    )

    account_summary = (
        calculate_account_score(
            account_summary
        )
    )

    print(
        "Creating missing-product "
        "expansion candidates..."
    )

    candidates = create_candidate_pairs(
        account_summary,
        products,
    )

    print(
        "Creating Salesforce-style "
        "CRM opportunities..."
    )

    opportunities = (
        create_crm_opportunities(
            candidates,
            analysis_date,
        )
    )

    validate_outputs(
        candidates,
        opportunities,
        adoption,
    )

    summary = create_summary(
        candidates,
        opportunities,
    )

    candidate_path = (
        PROCESSED_DATA_DIR
        / "account_expansion_candidates.csv"
    )

    opportunities_path = (
        PROCESSED_DATA_DIR
        / "crm_opportunities.csv"
    )

    summary_path = (
        DOCUMENTATION_DIR
        / "10_crm_expansion_summary.csv"
    )

    candidates.to_csv(
        candidate_path,
        index=False,
    )

    opportunities.to_csv(
        opportunities_path,
        index=False,
    )

    summary.to_csv(
        summary_path,
        index=False,
    )

    print("\nValidation results:")

    print(
        f"Expansion candidate rows: "
        f"{len(candidates):,}"
    )

    print(
        f"Candidate accounts: "
        f"{candidates['account_id'].nunique():,}"
    )

    print(
        f"CRM opportunities created: "
        f"{len(opportunities):,}"
    )

    print(
        "High-priority candidates: "
        f"{(
            candidates['priority_band']
            == 'High'
        ).sum():,}"
    )

    print(
        "Total opportunity pipeline: "
        f"{opportunities['opportunity_value'].sum():,.2f}"
    )

    print(
        "Weighted pipeline value: "
        f"{opportunities['weighted_pipeline_value'].sum():,.2f}"
    )

    print("\nProduct expansion summary:")

    print(
        summary.to_string(
            index=False
        )
    )

    print(f"\n[CREATED] {candidate_path}")
    print(f"[CREATED] {opportunities_path}")
    print(f"[CREATED] {summary_path}")

    print(
        "\nCRM opportunity and expansion "
        "analysis completed successfully."
    )


if __name__ == "__main__":
    main()
