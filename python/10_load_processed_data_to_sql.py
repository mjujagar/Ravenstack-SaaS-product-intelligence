"""Load trusted and observability CSV files into SQL Server.

The script:
1. Connects to the local SQL Server Express database.
2. Clears previously loaded trusted and observability records.
3. Loads processed CSV files in dependency-safe order.
4. Reconciles CSV and SQL row counts.
5. Saves a load reconciliation report.
"""

from pathlib import Path
import os

import numpy as np
import pandas as pd
import pyodbc
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]

PROCESSED_DATA_DIR = (
    PROJECT_ROOT
    / "data"
    / "Processed"
)

DOCUMENTATION_DIR = (
    PROJECT_ROOT
    / "documentation"
)

DOCUMENTATION_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

load_dotenv(PROJECT_ROOT / ".env")


TABLE_CONFIGS = [
    {
        "table_name": "trusted.products",
        "filename": "products.csv",
        "columns": [
            "product_id",
            "product_name",
            "product_category",
            "product_description",
        ],
        "date_columns": [],
        "boolean_columns": [],
    },
    {
        "table_name": "trusted.feature_catalog",
        "filename": "feature_catalog.csv",
        "columns": [
            "feature_id",
            "source_feature_name",
            "product_id",
            "feature_display_name",
            "feature_category",
            "product_name",
            "product_category",
        ],
        "date_columns": [],
        "boolean_columns": [],
    },
    {
        "table_name": "trusted.feature_usage",
        "filename": "trusted_feature_usage_enriched.csv",
        "columns": [
            "usage_id",
            "subscription_id",
            "account_id",
            "usage_date",
            "feature_name",
            "usage_count",
            "usage_duration_secs",
            "error_count",
            "is_beta_feature",
            "feature_id",
            "product_id",
            "feature_display_name",
            "feature_category",
            "product_name",
            "product_category",
        ],
        "date_columns": [
            "usage_date",
        ],
        "boolean_columns": [
            "is_beta_feature",
        ],
    },
    {
        "table_name": "trusted.account_product_entitlements",
        "filename": "account_product_entitlements.csv",
        "columns": [
            "account_id",
            "product_id",
            "product_name",
            "product_category",
            "entitlement_start_date",
            "licensed_seats",
            "product_mrr",
            "entitlement_status",
            "entitlement_basis",
            "synthetic_enrichment_flag",
        ],
        "date_columns": [
            "entitlement_start_date",
        ],
        "boolean_columns": [
            "synthetic_enrichment_flag",
        ],
    },
    {
        "table_name": "trusted.account_product_adoption",
        "filename": "account_product_adoption.csv",
        "columns": [
            "account_id",
            "product_id",
            "product_name",
            "product_category",
            "entitlement_start_date",
            "licensed_seats",
            "product_mrr",
            "entitlement_status",
            "entitlement_basis",
            "synthetic_enrichment_flag",
            "first_usage_date",
            "last_usage_date",
            "trusted_usage_rows",
            "total_usage_count",
            "total_usage_duration_seconds",
            "total_error_count",
            "distinct_features_used",
            "has_trusted_usage_flag",
            "usage_per_licensed_seat",
            "error_rate_percentage",
            "days_since_last_usage",
            "active_last_30_days_flag",
            "active_last_90_days_flag",
            "adoption_status",
            "underutilised_flag",
            "analysis_date",
        ],
        "date_columns": [
            "entitlement_start_date",
            "first_usage_date",
            "last_usage_date",
            "analysis_date",
        ],
        "boolean_columns": [
            "synthetic_enrichment_flag",
            "has_trusted_usage_flag",
            "active_last_30_days_flag",
            "active_last_90_days_flag",
            "underutilised_flag",
        ],
    },
    {
        "table_name": "trusted.account_expansion_candidates",
        "filename": "account_expansion_candidates.csv",
        "columns": [
            "account_id",
            "account_name",
            "industry",
            "country",
            "plan_tier",
            "account_seats",
            "current_product_count",
            "current_products",
            "total_product_mrr",
            "active_product_count",
            "underutilised_product_count",
            "average_adoption_weight",
            "target_product_id",
            "target_product_name",
            "target_product_category",
            "account_readiness_score",
            "target_product_fit_score",
            "expansion_score",
            "priority_band",
            "recommendation_reason",
            "synthetic_enrichment_flag",
        ],
        "date_columns": [],
        "boolean_columns": [
            "synthetic_enrichment_flag",
        ],
    },
    {
        "table_name": "trusted.crm_opportunities",
        "filename": "crm_opportunities.csv",
        "columns": [
            "opportunity_id",
            "account_id",
            "account_name",
            "target_product_id",
            "target_product_name",
            "opportunity_type",
            "opportunity_stage",
            "stage_probability_percentage",
            "opportunity_value",
            "weighted_pipeline_value",
            "created_date",
            "expected_close_date",
            "sales_owner",
            "opportunity_source",
            "expansion_score",
            "priority_band",
            "synthetic_enrichment_flag",
        ],
        "date_columns": [
            "created_date",
            "expected_close_date",
        ],
        "boolean_columns": [
            "synthetic_enrichment_flag",
        ],
    },
    {
        "table_name": "trusted.account_churn_reconciliation",
        "filename": "account_churn_reconciliation.csv",
        "columns": [
            "account_id",
            "account_name",
            "industry",
            "country",
            "signup_date",
            "referral_source",
            "plan_tier",
            "seats",
            "is_trial",
            "churn_flag",
            "source_churn_flag",
            "churn_event_count",
            "latest_churn_date",
            "reactivation_event_count",
            "has_churn_event_flag",
            "churn_status_match_flag",
        ],
        "date_columns": [
            "signup_date",
            "latest_churn_date",
        ],
        "boolean_columns": [
            "is_trial",
            "churn_flag",
            "source_churn_flag",
            "has_churn_event_flag",
            "churn_status_match_flag",
        ],
    },
    {
        "table_name": "observability.data_quality_exceptions",
        "filename": "data_quality_exceptions.csv",
        "columns": [
            "rule_id",
            "rule_name",
            "source_table",
            "record_id",
            "severity",
            "issue_description",
            "resolution_status",
        ],
        "date_columns": [],
        "boolean_columns": [],
    },
    {
        "table_name": "observability.pipeline_sla_targets",
        "filename": "pipeline_sla_targets.csv",
        "columns": [
            "pipeline_id",
            "pipeline_name",
            "source_system",
            "product_id",
            "product_name",
            "sla_minutes",
            "scheduled_hour",
            "baseline_expected_records",
            "assigned_team",
            "criticality",
            "synthetic_enrichment_flag",
        ],
        "date_columns": [],
        "boolean_columns": [
            "synthetic_enrichment_flag",
        ],
    },
    {
        "table_name": "observability.pipeline_runs",
        "filename": "pipeline_runs.csv",
        "columns": [
            "pipeline_run_id",
            "pipeline_id",
            "pipeline_name",
            "source_system",
            "product_id",
            "product_name",
            "run_date",
            "scheduled_start_time",
            "actual_start_time",
            "actual_end_time",
            "start_delay_minutes",
            "duration_minutes",
            "sla_minutes",
            "sla_met_flag",
            "expected_records",
            "processed_records",
            "record_variance",
            "record_variance_percentage",
            "records_rejected",
            "data_quality_pass_rate",
            "reconciliation_status",
            "freshness_lag_hours",
            "freshness_status",
            "run_status",
            "retry_count",
            "error_type",
            "root_cause_category",
            "error_message",
            "assigned_team",
            "synthetic_enrichment_flag",
        ],
        "date_columns": [
            "run_date",
            "scheduled_start_time",
            "actual_start_time",
            "actual_end_time",
        ],
        "boolean_columns": [
            "sla_met_flag",
            "synthetic_enrichment_flag",
        ],
    },
    {
        "table_name": "observability.pipeline_incidents",
        "filename": "pipeline_incidents.csv",
        "columns": [
            "incident_id",
            "pipeline_run_id",
            "pipeline_id",
            "pipeline_name",
            "product_id",
            "product_name",
            "detected_at",
            "severity",
            "incident_status",
            "error_type",
            "root_cause_category",
            "assigned_team",
            "resolution_hours",
            "resolved_at",
            "business_impact",
            "synthetic_enrichment_flag",
        ],
        "date_columns": [
            "detected_at",
            "resolved_at",
        ],
        "boolean_columns": [
            "synthetic_enrichment_flag",
        ],
    },
]


def select_odbc_driver() -> str:
    """Select an installed SQL Server ODBC driver."""
    available_drivers = pyodbc.drivers()

    preferred_drivers = [
        "ODBC Driver 18 for SQL Server",
        "ODBC Driver 17 for SQL Server",
    ]

    for driver in preferred_drivers:
        if driver in available_drivers:
            return driver

    raise RuntimeError(
        "No supported SQL Server ODBC driver was found. "
        f"Available drivers: {available_drivers}"
    )


def create_connection() -> pyodbc.Connection:
    """Connect to the project SQL Server database."""
    server = os.getenv(
        "SQL_SERVER",
        r"localhost\SQLEXPRESS",
    )

    database = os.getenv(
        "SQL_DATABASE",
        "B2B_SaaS_Product_Intelligence",
    )

    driver = select_odbc_driver()

    connection_string = (
        f"DRIVER={{{driver}}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        "Trusted_Connection=yes;"
        "Encrypt=yes;"
        "TrustServerCertificate=yes;"
    )

    print(f"Using driver: {driver}")
    print(f"Connecting to: {server}")
    print(f"Database: {database}")

    return pyodbc.connect(
        connection_string,
        timeout=30,
    )


def convert_to_boolean(value: object) -> object:
    """Convert common Boolean formats into SQL-compatible values."""
    if value is None or pd.isna(value):
        return None

    if isinstance(value, (bool, np.bool_)):
        return bool(value)

    normalised_value = str(value).strip().lower()

    if normalised_value in {
        "true",
        "1",
        "yes",
        "y",
    }:
        return True

    if normalised_value in {
        "false",
        "0",
        "no",
        "n",
    }:
        return False

    raise ValueError(
        f"Unrecognised Boolean value: {value}"
    )


def normalise_value(value: object) -> object:
    """Convert pandas and NumPy values into SQL-compatible values."""
    if value is None:
        return None

    if pd.isna(value):
        return None

    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()

    if isinstance(value, np.generic):
        return value.item()

    return value


def load_dataframe(
    filename: str,
    date_columns: list[str],
    boolean_columns: list[str],
) -> pd.DataFrame:
    """Read and prepare one processed CSV file."""
    file_path = PROCESSED_DATA_DIR / filename

    if not file_path.exists():
        raise FileNotFoundError(
            f"Processed file not found: {file_path}"
        )

    dataframe = pd.read_csv(
        file_path,
        low_memory=False,
    )

    for column_name in date_columns:
        if column_name not in dataframe.columns:
            raise ValueError(
                f"{filename} is missing date column "
                f"{column_name}."
            )

        dataframe[column_name] = pd.to_datetime(
            dataframe[column_name],
            errors="coerce",
        )

    for column_name in boolean_columns:
        if column_name not in dataframe.columns:
            raise ValueError(
                f"{filename} is missing Boolean column "
                f"{column_name}."
            )

        dataframe[column_name] = (
            dataframe[column_name]
            .apply(convert_to_boolean)
        )

    return dataframe


def clear_existing_data(
    cursor: pyodbc.Cursor,
) -> None:
    """Delete existing data in dependency-safe order."""
    delete_statements = [
        "DELETE FROM observability.pipeline_incidents;",
        "DELETE FROM observability.pipeline_runs;",
        "DELETE FROM observability.pipeline_sla_targets;",
        "DELETE FROM observability.data_quality_exceptions;",

        "DELETE FROM trusted.crm_opportunities;",
        "DELETE FROM trusted.account_expansion_candidates;",
        "DELETE FROM trusted.account_product_adoption;",
        "DELETE FROM trusted.account_product_entitlements;",
        "DELETE FROM trusted.feature_usage;",
        "DELETE FROM trusted.feature_catalog;",
        "DELETE FROM trusted.products;",
        "DELETE FROM trusted.account_churn_reconciliation;",
    ]

    for statement in delete_statements:
        cursor.execute(statement)

    cursor.execute(
        "DBCC CHECKIDENT "
        "('trusted.feature_usage', RESEED, 0);"
    )

    cursor.execute(
        "DBCC CHECKIDENT "
        "('trusted.account_expansion_candidates', RESEED, 0);"
    )

    cursor.execute(
        "DBCC CHECKIDENT "
        "('observability.data_quality_exceptions', RESEED, 0);"
    )


def load_table(
    cursor: pyodbc.Cursor,
    table_name: str,
    dataframe: pd.DataFrame,
    columns: list[str],
) -> int:
    """Insert one DataFrame into one SQL table."""
    missing_columns = [
        column_name
        for column_name in columns
        if column_name not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            f"{table_name} is missing columns: "
            f"{missing_columns}"
        )

    column_list = ", ".join(
        f"[{column_name}]"
        for column_name in columns
    )

    placeholders = ", ".join(
        "?"
        for _ in columns
    )

    insert_statement = (
        f"INSERT INTO {table_name} "
        f"({column_list}) "
        f"VALUES ({placeholders});"
    )

    rows = [
        tuple(
            normalise_value(value)
            for value in row
        )
        for row in dataframe[
            columns
        ].itertuples(
            index=False,
            name=None,
        )
    ]

    if not rows:
        return 0

    cursor.fast_executemany = True
    batch_size = 1000

    for start_position in range(
        0,
        len(rows),
        batch_size,
    ):
        batch = rows[
            start_position:
            start_position + batch_size
        ]

        cursor.executemany(
            insert_statement,
            batch,
        )

    return len(rows)


def get_sql_row_count(
    cursor: pyodbc.Cursor,
    table_name: str,
) -> int:
    """Return a SQL table's current row count."""
    cursor.execute(
        f"SELECT COUNT(*) FROM {table_name};"
    )

    return int(cursor.fetchone()[0])


def main() -> None:
    """Load all trusted and observability data."""
    connection = create_connection()
    connection.autocommit = False

    reconciliation_records: list[
        dict[str, object]
    ] = []

    try:
        cursor = connection.cursor()

        print("\nConnected successfully.")
        print("Clearing existing processed SQL data...")

        clear_existing_data(cursor)

        for config in TABLE_CONFIGS:
            table_name = config["table_name"]
            filename = config["filename"]
            columns = config["columns"]
            date_columns = config["date_columns"]
            boolean_columns = config["boolean_columns"]

            print(
                f"\nLoading {filename} "
                f"into {table_name}..."
            )

            dataframe = load_dataframe(
                filename=filename,
                date_columns=date_columns,
                boolean_columns=boolean_columns,
            )

            csv_row_count = len(dataframe)

            inserted_row_count = load_table(
                cursor=cursor,
                table_name=table_name,
                dataframe=dataframe,
                columns=columns,
            )

            sql_row_count = get_sql_row_count(
                cursor,
                table_name,
            )

            reconciliation_status = (
                "PASS"
                if (
                    csv_row_count
                    == inserted_row_count
                    == sql_row_count
                )
                else "FAIL"
            )

            reconciliation_records.append(
                {
                    "table_name": table_name,
                    "source_file": filename,
                    "csv_row_count": csv_row_count,
                    "inserted_row_count": inserted_row_count,
                    "sql_row_count": sql_row_count,
                    "reconciliation_status": (
                        reconciliation_status
                    ),
                }
            )

            print(
                f"CSV rows: {csv_row_count:,} | "
                f"SQL rows: {sql_row_count:,} | "
                f"Status: {reconciliation_status}"
            )

        reconciliation = pd.DataFrame(
            reconciliation_records
        )

        failed_tables = reconciliation[
            reconciliation[
                "reconciliation_status"
            ]
            != "PASS"
        ]

        if not failed_tables.empty:
            raise RuntimeError(
                "One or more processed-table loads "
                "failed reconciliation."
            )

        connection.commit()

        report_path = (
            DOCUMENTATION_DIR
            / "14_sql_processed_load_reconciliation.csv"
        )

        reconciliation.to_csv(
            report_path,
            index=False,
        )

        print("\nProcessed SQL load reconciliation:")

        print(
            reconciliation.to_string(
                index=False,
            )
        )

        print(f"\n[CREATED] {report_path}")

        print(
            "\nAll trusted and observability "
            "tables loaded successfully."
        )

    except Exception:
        connection.rollback()

        print(
            "\nAn error occurred. All changes "
            "have been rolled back."
        )

        raise

    finally:
        connection.close()


if __name__ == "__main__":
    main()
