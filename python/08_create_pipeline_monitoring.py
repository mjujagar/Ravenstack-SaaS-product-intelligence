"""Create pipeline runs, reliability metrics and incident records.

This script generates deterministic synthetic monitoring data for
six enterprise data pipelines. The output supports analysis of
pipeline success, SLA compliance, freshness, reconciliation and
incident resolution.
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
    / "Processed"
)

DOCUMENTATION_DIR = (
    PROJECT_ROOT
    / "Documentation"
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
NUMBER_OF_DAYS = 60


PIPELINE_CONFIGS = [
    {
        "pipeline_id": "PL-001",
        "pipeline_name": "PlanCore Product Usage",
        "source_system": "PlanCore Product Database",
        "product_id": "P001",
        "product_name": "PlanCore",
        "sla_minutes": 30,
        "scheduled_hour": 2,
        "failure_probability": 0.03,
        "warning_probability": 0.08,
        "assigned_team": "Product Data Engineering",
    },
    {
        "pipeline_id": "PL-002",
        "pipeline_name": "ResourceFlow Product Usage",
        "source_system": "ResourceFlow Product Database",
        "product_id": "P002",
        "product_name": "ResourceFlow",
        "sla_minutes": 30,
        "scheduled_hour": 2,
        "failure_probability": 0.04,
        "warning_probability": 0.09,
        "assigned_team": "Product Data Engineering",
    },
    {
        "pipeline_id": "PL-003",
        "pipeline_name": "WorkSync Product Usage",
        "source_system": "WorkSync Product Database",
        "product_id": "P003",
        "product_name": "WorkSync",
        "sla_minutes": 30,
        "scheduled_hour": 2,
        "failure_probability": 0.08,
        "warning_probability": 0.12,
        "assigned_team": "Product Data Engineering",
    },
    {
        "pipeline_id": "PL-004",
        "pipeline_name": "CRM Accounts",
        "source_system": "Salesforce-Style CRM",
        "product_id": None,
        "product_name": "All Products",
        "sla_minutes": 20,
        "scheduled_hour": 3,
        "failure_probability": 0.03,
        "warning_probability": 0.08,
        "assigned_team": "CRM Operations",
    },
    {
        "pipeline_id": "PL-005",
        "pipeline_name": "Subscription Billing",
        "source_system": "Billing Platform",
        "product_id": None,
        "product_name": "All Products",
        "sla_minutes": 45,
        "scheduled_hour": 4,
        "failure_probability": 0.02,
        "warning_probability": 0.06,
        "assigned_team": "Revenue Data Operations",
    },
    {
        "pipeline_id": "PL-006",
        "pipeline_name": "Support Tickets",
        "source_system": "Customer Support Platform",
        "product_id": None,
        "product_name": "All Products",
        "sla_minutes": 25,
        "scheduled_hour": 5,
        "failure_probability": 0.05,
        "warning_probability": 0.10,
        "assigned_team": "Customer Data Operations",
    },
]


FAILURE_REASONS = [
    {
        "error_type": "API Timeout",
        "root_cause_category": "Source Connectivity",
        "error_message": (
            "The source API did not respond within "
            "the configured timeout period."
        ),
    },
    {
        "error_type": "Authentication Failure",
        "root_cause_category": "Access and Authentication",
        "error_message": (
            "The source-system authentication token "
            "was rejected or had expired."
        ),
    },
    {
        "error_type": "Schema Change",
        "root_cause_category": "Schema and Structure",
        "error_message": (
            "An unexpected source column or data type "
            "caused the transformation step to fail."
        ),
    },
    {
        "error_type": "Source Delay",
        "root_cause_category": "Source Availability",
        "error_message": (
            "The source extract was not available by "
            "the scheduled processing time."
        ),
    },
    {
        "error_type": "Null Key Spike",
        "root_cause_category": "Data Quality",
        "error_message": (
            "The volume of records with missing business "
            "keys exceeded the configured threshold."
        ),
    },
    {
        "error_type": "Duplicate Record Spike",
        "root_cause_category": "Data Quality",
        "error_message": (
            "Duplicate source records exceeded the "
            "configured reconciliation tolerance."
        ),
    },
]


def load_reference_counts() -> tuple[
    dict[str, int],
    pd.Timestamp,
]:
    """Load source record counts used as pipeline baselines."""
    trusted_usage = pd.read_csv(
        PROCESSED_DATA_DIR
        / "trusted_feature_usage_enriched.csv",
        low_memory=False,
    )

    trusted_usage["usage_date"] = pd.to_datetime(
        trusted_usage["usage_date"],
        errors="coerce",
    )

    product_counts = (
        trusted_usage.groupby(
            "product_id"
        )["usage_id"]
        .count()
        .to_dict()
    )

    accounts = pd.read_csv(
        RAW_DATA_DIR
        / "ravenstack_accounts.csv"
    )

    subscriptions = pd.read_csv(
        RAW_DATA_DIR
        / "ravenstack_subscriptions.csv"
    )

    support_tickets = pd.read_csv(
        RAW_DATA_DIR
        / "ravenstack_support_tickets.csv"
    )

    baseline_counts = {
        "PL-001": int(
            product_counts.get("P001", 0)
        ),
        "PL-002": int(
            product_counts.get("P002", 0)
        ),
        "PL-003": int(
            product_counts.get("P003", 0)
        ),
        "PL-004": len(accounts),
        "PL-005": len(subscriptions),
        "PL-006": len(support_tickets),
    }

    analysis_date = trusted_usage[
        "usage_date"
    ].max()

    if pd.isna(analysis_date):
        raise ValueError(
            "No valid usage dates were found."
        )

    return baseline_counts, analysis_date


def create_sla_table(
    baseline_counts: dict[str, int],
) -> pd.DataFrame:
    """Create one SLA definition row for every pipeline."""
    records: list[dict[str, object]] = []

    for config in PIPELINE_CONFIGS:
        records.append(
            {
                "pipeline_id": config["pipeline_id"],
                "pipeline_name": config[
                    "pipeline_name"
                ],
                "source_system": config[
                    "source_system"
                ],
                "product_id": config["product_id"],
                "product_name": config[
                    "product_name"
                ],
                "sla_minutes": config[
                    "sla_minutes"
                ],
                "scheduled_hour": config[
                    "scheduled_hour"
                ],
                "baseline_expected_records": (
                    baseline_counts[
                        config["pipeline_id"]
                    ]
                ),
                "assigned_team": config[
                    "assigned_team"
                ],
                "criticality": (
                    "Critical"
                    if config["pipeline_id"]
                    in ["PL-001", "PL-002", "PL-003", "PL-005"]
                    else "High"
                ),
                "synthetic_enrichment_flag": True,
            }
        )

    return pd.DataFrame(records)


def select_initial_status(
    random_generator: np.random.Generator,
    failure_probability: float,
    warning_probability: float,
) -> str:
    """Select Success, Warning or Failed."""
    random_value = random_generator.random()

    if random_value < failure_probability:
        return "Failed"

    if random_value < (
        failure_probability
        + warning_probability
    ):
        return "Warning"

    return "Success"


def create_pipeline_runs(
    baseline_counts: dict[str, int],
    analysis_date: pd.Timestamp,
) -> pd.DataFrame:
    """Generate pipeline execution records."""
    random_generator = np.random.default_rng(
        RANDOM_SEED
    )

    start_date = (
        analysis_date
        - pd.Timedelta(
            days=NUMBER_OF_DAYS - 1
        )
    )

    run_dates = pd.date_range(
        start=start_date,
        end=analysis_date,
        freq="D",
    )

    records: list[dict[str, object]] = []
    run_number = 1

    for day_number, run_date in enumerate(
        run_dates
    ):
        for config in PIPELINE_CONFIGS:
            initial_status = (
                select_initial_status(
                    random_generator,
                    config[
                        "failure_probability"
                    ],
                    config[
                        "warning_probability"
                    ],
                )
            )

            baseline_count = baseline_counts[
                config["pipeline_id"]
            ]

            growth_factor = (
                1
                + (day_number * 0.0005)
            )

            expected_noise = (
                random_generator.normal(
                    loc=0,
                    scale=0.003,
                )
            )

            expected_records = max(
                1,
                int(
                    round(
                        baseline_count
                        * growth_factor
                        * (1 + expected_noise)
                    )
                ),
            )

            start_delay_minutes = max(
                0,
                int(
                    round(
                        random_generator.normal(
                            loc=3,
                            scale=3,
                        )
                    )
                ),
            )

            scheduled_start = (
                run_date.normalize()
                + pd.Timedelta(
                    hours=config[
                        "scheduled_hour"
                    ]
                )
            )

            actual_start = (
                scheduled_start
                + pd.Timedelta(
                    minutes=start_delay_minutes
                )
            )

            error_type = None
            error_message = None
            root_cause_category = None
            retry_count = 0

            if initial_status == "Success":
                variance_percentage = (
                    random_generator.normal(
                        loc=0,
                        scale=0.15,
                    )
                )

                processed_records = max(
                    0,
                    int(
                        round(
                            expected_records
                            * (
                                1
                                + (
                                    variance_percentage
                                    / 100
                                )
                            )
                        )
                    ),
                )

                duration_minutes = max(
                    3,
                    float(
                        random_generator.normal(
                            loc=(
                                config[
                                    "sla_minutes"
                                ]
                                * 0.65
                            ),
                            scale=4,
                        )
                    ),
                )

                data_quality_pass_rate = (
                    random_generator.uniform(
                        98.2,
                        100.0,
                    )
                )

                freshness_lag_hours = (
                    random_generator.uniform(
                        0.2,
                        1.0,
                    )
                )

            elif initial_status == "Warning":
                variance_direction = (
                    random_generator.choice(
                        [-1, 1]
                    )
                )

                variance_percentage = (
                    variance_direction
                    * random_generator.uniform(
                        0.8,
                        4.5,
                    )
                )

                processed_records = max(
                    0,
                    int(
                        round(
                            expected_records
                            * (
                                1
                                + (
                                    variance_percentage
                                    / 100
                                )
                            )
                        )
                    ),
                )

                duration_minutes = max(
                    5,
                    float(
                        random_generator.normal(
                            loc=(
                                config[
                                    "sla_minutes"
                                ]
                                * 1.10
                            ),
                            scale=7,
                        )
                    ),
                )

                data_quality_pass_rate = (
                    random_generator.uniform(
                        93.0,
                        98.3,
                    )
                )

                freshness_lag_hours = (
                    random_generator.uniform(
                        1.0,
                        4.0,
                    )
                )

                selected_issue = (
                    random_generator.choice(
                        FAILURE_REASONS
                    )
                )

                error_type = selected_issue[
                    "error_type"
                ]
                error_message = selected_issue[
                    "error_message"
                ]
                root_cause_category = (
                    selected_issue[
                        "root_cause_category"
                    ]
                )

                retry_count = int(
                    random_generator.integers(
                        0,
                        2,
                    )
                )

            else:
                selected_issue = (
                    random_generator.choice(
                        FAILURE_REASONS
                    )
                )

                error_type = selected_issue[
                    "error_type"
                ]
                error_message = selected_issue[
                    "error_message"
                ]
                root_cause_category = (
                    selected_issue[
                        "root_cause_category"
                    ]
                )

                complete_failure = (
                    random_generator.random()
                    < 0.35
                )

                if complete_failure:
                    processed_records = 0
                else:
                    processed_records = int(
                        round(
                            expected_records
                            * random_generator.uniform(
                                0.10,
                                0.70,
                            )
                        )
                    )

                duration_minutes = max(
                    2,
                    float(
                        random_generator.normal(
                            loc=(
                                config[
                                    "sla_minutes"
                                ]
                                * 1.20
                            ),
                            scale=12,
                        )
                    ),
                )

                data_quality_pass_rate = (
                    random_generator.uniform(
                        0.0,
                        92.0,
                    )
                )

                freshness_lag_hours = (
                    random_generator.uniform(
                        4.0,
                        24.0,
                    )
                )

                retry_count = int(
                    random_generator.integers(
                        1,
                        4,
                    )
                )

            duration_minutes = round(
                duration_minutes,
                2,
            )

            actual_end = (
                actual_start
                + pd.Timedelta(
                    minutes=duration_minutes
                )
            )

            record_variance = (
                processed_records
                - expected_records
            )

            record_variance_percentage = (
                record_variance
                / expected_records
                * 100
            )

            records_rejected = max(
                0,
                int(
                    round(
                        processed_records
                        * (
                            100
                            - data_quality_pass_rate
                        )
                        / 100
                    )
                ),
            )

            sla_met_flag = (
                duration_minutes
                <= config["sla_minutes"]
            )

            if freshness_lag_hours <= 1:
                freshness_status = "Current"
            elif freshness_lag_hours <= 4:
                freshness_status = "Delayed"
            else:
                freshness_status = "Stale"

            absolute_variance_percentage = abs(
                record_variance_percentage
            )

            if (
                absolute_variance_percentage
                <= 0.5
                and data_quality_pass_rate
                >= 98
                and initial_status
                == "Success"
            ):
                reconciliation_status = "Pass"

            elif (
                absolute_variance_percentage
                <= 4.5
                and data_quality_pass_rate
                >= 93
                and initial_status
                != "Failed"
            ):
                reconciliation_status = "Warning"

            else:
                reconciliation_status = "Fail"

            run_status = initial_status

            if (
                run_status == "Success"
                and (
                    not sla_met_flag
                    or reconciliation_status
                    != "Pass"
                )
            ):
                run_status = "Warning"

            records.append(
                {
                    "pipeline_run_id": (
                        f"RUN-{run_number:05d}"
                    ),
                    "pipeline_id": config[
                        "pipeline_id"
                    ],
                    "pipeline_name": config[
                        "pipeline_name"
                    ],
                    "source_system": config[
                        "source_system"
                    ],
                    "product_id": config[
                        "product_id"
                    ],
                    "product_name": config[
                        "product_name"
                    ],
                    "run_date": run_date.date(),
                    "scheduled_start_time": (
                        scheduled_start
                    ),
                    "actual_start_time": (
                        actual_start
                    ),
                    "actual_end_time": actual_end,
                    "start_delay_minutes": (
                        start_delay_minutes
                    ),
                    "duration_minutes": (
                        duration_minutes
                    ),
                    "sla_minutes": config[
                        "sla_minutes"
                    ],
                    "sla_met_flag": (
                        sla_met_flag
                    ),
                    "expected_records": (
                        expected_records
                    ),
                    "processed_records": (
                        processed_records
                    ),
                    "record_variance": (
                        record_variance
                    ),
                    "record_variance_percentage": (
                        round(
                            record_variance_percentage,
                            2,
                        )
                    ),
                    "records_rejected": (
                        records_rejected
                    ),
                    "data_quality_pass_rate": (
                        round(
                            data_quality_pass_rate,
                            2,
                        )
                    ),
                    "reconciliation_status": (
                        reconciliation_status
                    ),
                    "freshness_lag_hours": (
                        round(
                            freshness_lag_hours,
                            2,
                        )
                    ),
                    "freshness_status": (
                        freshness_status
                    ),
                    "run_status": run_status,
                    "retry_count": retry_count,
                    "error_type": error_type,
                    "root_cause_category": (
                        root_cause_category
                    ),
                    "error_message": error_message,
                    "assigned_team": config[
                        "assigned_team"
                    ],
                    "synthetic_enrichment_flag": True,
                }
            )

            run_number += 1

    return pd.DataFrame(records)


def determine_severity(
    row: pd.Series,
) -> str:
    """Determine incident severity from pipeline impact."""
    if (
        row["run_status"] == "Failed"
        and row["pipeline_id"]
        in ["PL-001", "PL-002", "PL-003", "PL-005"]
    ):
        return "Critical"

    if (
        row["run_status"] == "Failed"
        or abs(
            row[
                "record_variance_percentage"
            ]
        ) > 10
    ):
        return "High"

    if (
        not row["sla_met_flag"]
        or row[
            "reconciliation_status"
        ] == "Fail"
    ):
        return "Medium"

    return "Low"


def create_pipeline_incidents(
    pipeline_runs: pd.DataFrame,
    analysis_date: pd.Timestamp,
) -> pd.DataFrame:
    """Create incident records from problematic pipeline runs."""
    random_generator = np.random.default_rng(
        RANDOM_SEED + 100
    )

    incident_source = pipeline_runs[
        (
            pipeline_runs["run_status"]
            != "Success"
        )
        | (
            ~pipeline_runs["sla_met_flag"]
        )
        | (
            pipeline_runs[
                "reconciliation_status"
            ]
            == "Fail"
        )
    ].copy()

    records: list[dict[str, object]] = []

    for incident_number, (_, row) in enumerate(
        incident_source.iterrows(),
        start=1,
    ):
        severity = determine_severity(row)

        detected_at = pd.to_datetime(
            row["actual_end_time"]
        )

        age_days = (
            analysis_date.normalize()
            - detected_at.normalize()
        ).days

        remains_open = (
            age_days <= 5
            and random_generator.random()
            < 0.45
        )

        if remains_open:
            incident_status = "Open"
            resolution_hours = None
            resolved_at = None

        else:
            incident_status = "Resolved"

            resolution_range = {
                "Critical": (2, 18),
                "High": (3, 28),
                "Medium": (2, 20),
                "Low": (1, 12),
            }[severity]

            resolution_hours = round(
                float(
                    random_generator.uniform(
                        resolution_range[0],
                        resolution_range[1],
                    )
                ),
                2,
            )

            resolved_at = (
                detected_at
                + pd.Timedelta(
                    hours=resolution_hours
                )
            )

        if row["run_status"] == "Failed":
            business_impact = (
                "The reporting dataset was incomplete "
                "or unavailable until pipeline recovery."
            )
        elif not row["sla_met_flag"]:
            business_impact = (
                "The reporting refresh was delayed "
                "beyond the agreed processing SLA."
            )
        else:
            business_impact = (
                "The report was available, but record "
                "reconciliation required investigation."
            )

        records.append(
            {
                "incident_id": (
                    f"INC-{incident_number:04d}"
                ),
                "pipeline_run_id": row[
                    "pipeline_run_id"
                ],
                "pipeline_id": row[
                    "pipeline_id"
                ],
                "pipeline_name": row[
                    "pipeline_name"
                ],
                "product_id": row[
                    "product_id"
                ],
                "product_name": row[
                    "product_name"
                ],
                "detected_at": detected_at,
                "severity": severity,
                "incident_status": (
                    incident_status
                ),
                "error_type": row[
                    "error_type"
                ],
                "root_cause_category": (
                    row[
                        "root_cause_category"
                    ]
                ),
                "assigned_team": row[
                    "assigned_team"
                ],
                "resolution_hours": (
                    resolution_hours
                ),
                "resolved_at": resolved_at,
                "business_impact": (
                    business_impact
                ),
                "synthetic_enrichment_flag": True,
            }
        )

    return pd.DataFrame(records)


def create_reliability_summary(
    pipeline_runs: pd.DataFrame,
    incidents: pd.DataFrame,
) -> pd.DataFrame:
    """Summarise reliability metrics for each pipeline."""
    summary = (
        pipeline_runs.groupby(
            [
                "pipeline_id",
                "pipeline_name",
                "source_system",
                "product_name",
            ],
            as_index=False,
        )
        .agg(
            total_runs=(
                "pipeline_run_id",
                "count",
            ),
            successful_runs=(
                "run_status",
                lambda values: int(
                    (
                        values == "Success"
                    ).sum()
                ),
            ),
            warning_runs=(
                "run_status",
                lambda values: int(
                    (
                        values == "Warning"
                    ).sum()
                ),
            ),
            failed_runs=(
                "run_status",
                lambda values: int(
                    (
                        values == "Failed"
                    ).sum()
                ),
            ),
            sla_met_runs=(
                "sla_met_flag",
                "sum",
            ),
            reconciliation_passes=(
                "reconciliation_status",
                lambda values: int(
                    (
                        values == "Pass"
                    ).sum()
                ),
            ),
            average_duration_minutes=(
                "duration_minutes",
                "mean",
            ),
            average_freshness_lag_hours=(
                "freshness_lag_hours",
                "mean",
            ),
            average_data_quality_pass_rate=(
                "data_quality_pass_rate",
                "mean",
            ),
            total_records_rejected=(
                "records_rejected",
                "sum",
            ),
        )
    )

    summary["pipeline_success_rate"] = (
        summary["successful_runs"]
        / summary["total_runs"]
        * 100
    ).round(2)

    summary["sla_compliance_rate"] = (
        summary["sla_met_runs"]
        / summary["total_runs"]
        * 100
    ).round(2)

    summary[
        "reconciliation_pass_rate"
    ] = (
        summary["reconciliation_passes"]
        / summary["total_runs"]
        * 100
    ).round(2)

    summary[
        "average_duration_minutes"
    ] = (
        summary[
            "average_duration_minutes"
        ]
        .round(2)
    )

    summary[
        "average_freshness_lag_hours"
    ] = (
        summary[
            "average_freshness_lag_hours"
        ]
        .round(2)
    )

    summary[
        "average_data_quality_pass_rate"
    ] = (
        summary[
            "average_data_quality_pass_rate"
        ]
        .round(2)
    )

    open_incidents = (
        incidents[
            incidents["incident_status"]
            == "Open"
        ]
        .groupby(
            "pipeline_id"
        )["incident_id"]
        .count()
        .rename("open_incidents")
        .reset_index()
    )

    summary = summary.merge(
        open_incidents,
        on="pipeline_id",
        how="left",
        validate="one_to_one",
    )

    summary["open_incidents"] = (
        summary["open_incidents"]
        .fillna(0)
        .astype(int)
    )

    return summary


def create_incident_summary(
    incidents: pd.DataFrame,
) -> pd.DataFrame:
    """Summarise incidents by root cause and severity."""
    if incidents.empty:
        return pd.DataFrame(
            columns=[
                "root_cause_category",
                "severity",
                "incident_count",
                "open_incident_count",
                "average_resolution_hours",
            ]
        )

    summary = (
        incidents.groupby(
            [
                "root_cause_category",
                "severity",
            ],
            dropna=False,
            as_index=False,
        )
        .agg(
            incident_count=(
                "incident_id",
                "count",
            ),
            open_incident_count=(
                "incident_status",
                lambda values: int(
                    (
                        values == "Open"
                    ).sum()
                ),
            ),
            average_resolution_hours=(
                "resolution_hours",
                "mean",
            ),
        )
    )

    summary[
        "root_cause_category"
    ] = (
        summary[
            "root_cause_category"
        ]
        .fillna(
            "Performance and SLA"
        )
    )

    summary[
        "average_resolution_hours"
    ] = (
        summary[
            "average_resolution_hours"
        ]
        .round(2)
    )

    return summary.sort_values(
        by=[
            "incident_count",
            "severity",
        ],
        ascending=[
            False,
            True,
        ],
    )


def validate_outputs(
    pipeline_runs: pd.DataFrame,
    incidents: pd.DataFrame,
) -> None:
    """Validate key rules before files are saved."""
    expected_run_count = (
        NUMBER_OF_DAYS
        * len(PIPELINE_CONFIGS)
    )

    if len(pipeline_runs) != expected_run_count:
        raise ValueError(
            "Unexpected pipeline-run count. "
            f"Expected {expected_run_count}, "
            f"received {len(pipeline_runs)}."
        )

    if pipeline_runs[
        "pipeline_run_id"
    ].duplicated().any():
        raise ValueError(
            "Duplicate pipeline-run IDs detected."
        )

    if (
        pipeline_runs["processed_records"]
        < 0
    ).any():
        raise ValueError(
            "Processed record counts cannot be negative."
        )

    if not pipeline_runs[
        "data_quality_pass_rate"
    ].between(
        0,
        100,
    ).all():
        raise ValueError(
            "Data-quality pass rates must be "
            "between zero and 100."
        )

    if (
        not incidents.empty
        and incidents[
            "incident_id"
        ].duplicated().any()
    ):
        raise ValueError(
            "Duplicate incident IDs detected."
        )


def main() -> None:
    """Create and save pipeline-monitoring datasets."""
    print(
        "Loading source counts and "
        "analysis date..."
    )

    (
        baseline_counts,
        analysis_date,
    ) = load_reference_counts()

    print(
        f"Analysis date: "
        f"{analysis_date.date()}"
    )

    print(
        "Creating pipeline SLA definitions..."
    )

    sla_targets = create_sla_table(
        baseline_counts
    )

    print(
        "Generating 60 days of "
        "pipeline-run history..."
    )

    pipeline_runs = create_pipeline_runs(
        baseline_counts,
        analysis_date,
    )

    print(
        "Creating operational "
        "incident records..."
    )

    incidents = create_pipeline_incidents(
        pipeline_runs,
        analysis_date,
    )

    validate_outputs(
        pipeline_runs,
        incidents,
    )

    reliability_summary = (
        create_reliability_summary(
            pipeline_runs,
            incidents,
        )
    )

    incident_summary = (
        create_incident_summary(
            incidents
        )
    )

    sla_path = (
        PROCESSED_DATA_DIR
        / "pipeline_sla_targets.csv"
    )

    runs_path = (
        PROCESSED_DATA_DIR
        / "pipeline_runs.csv"
    )

    incidents_path = (
        PROCESSED_DATA_DIR
        / "pipeline_incidents.csv"
    )

    reliability_summary_path = (
        DOCUMENTATION_DIR
        / "11_pipeline_reliability_summary.csv"
    )

    incident_summary_path = (
        DOCUMENTATION_DIR
        / "12_pipeline_incident_summary.csv"
    )

    sla_targets.to_csv(
        sla_path,
        index=False,
    )

    pipeline_runs.to_csv(
        runs_path,
        index=False,
    )

    incidents.to_csv(
        incidents_path,
        index=False,
    )

    reliability_summary.to_csv(
        reliability_summary_path,
        index=False,
    )

    incident_summary.to_csv(
        incident_summary_path,
        index=False,
    )

    print("\nValidation summary:")

    print(
        f"Pipeline definitions: "
        f"{len(sla_targets):,}"
    )

    print(
        f"Pipeline runs created: "
        f"{len(pipeline_runs):,}"
    )

    print(
        f"Successful runs: "
        f"{(
            pipeline_runs['run_status']
            == 'Success'
        ).sum():,}"
    )

    print(
        f"Warning runs: "
        f"{(
            pipeline_runs['run_status']
            == 'Warning'
        ).sum():,}"
    )

    print(
        f"Failed runs: "
        f"{(
            pipeline_runs['run_status']
            == 'Failed'
        ).sum():,}"
    )

    print(
        f"Incidents created: "
        f"{len(incidents):,}"
    )

    print(
        f"Open incidents: "
        f"{(
            incidents['incident_status']
            == 'Open'
        ).sum():,}"
    )

    print("\nPipeline reliability summary:")

    print(
        reliability_summary.to_string(
            index=False
        )
    )

    print(f"\n[CREATED] {sla_path}")
    print(f"[CREATED] {runs_path}")
    print(f"[CREATED] {incidents_path}")
    print(
        f"[CREATED] "
        f"{reliability_summary_path}"
    )
    print(
        f"[CREATED] "
        f"{incident_summary_path}"
    )

    print(
        "\nPipeline monitoring and incident "
        "generation completed successfully."
    )


if __name__ == "__main__":
    main()
