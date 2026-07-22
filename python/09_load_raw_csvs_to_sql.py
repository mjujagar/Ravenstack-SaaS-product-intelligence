"""Load the five original RavenStack CSV files into SQL Server.

The script:
1. Connects using Windows Authentication.
2. Clears previously loaded raw records.
3. Loads every CSV into its corresponding raw SQL table.
4. Reconciles SQL row counts against CSV row counts.
5. Creates a load-reconciliation report.
"""

from pathlib import Path
import os

import numpy as np
import pandas as pd
import pyodbc
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_DATA_DIR = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "kaggle_saas"
)

DOCUMENTATION_DIR = (
    PROJECT_ROOT
    / "Documentation"
)

DOCUMENTATION_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

load_dotenv(PROJECT_ROOT / ".env")


TABLE_CONFIGS = {
    "raw.accounts": {
        "filename": "ravenstack_accounts.csv",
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
        ],
        "date_columns": [
            "signup_date",
        ],
    },
    "raw.subscriptions": {
        "filename": "ravenstack_subscriptions.csv",
        "columns": [
            "subscription_id",
            "account_id",
            "start_date",
            "end_date",
            "plan_tier",
            "seats",
            "mrr_amount",
            "arr_amount",
            "is_trial",
            "upgrade_flag",
            "downgrade_flag",
            "churn_flag",
            "billing_frequency",
            "auto_renew_flag",
        ],
        "date_columns": [
            "start_date",
            "end_date",
        ],
    },
    "raw.feature_usage": {
        "filename": "ravenstack_feature_usage.csv",
        "columns": [
            "usage_id",
            "subscription_id",
            "usage_date",
            "feature_name",
            "usage_count",
            "usage_duration_secs",
            "error_count",
            "is_beta_feature",
        ],
        "date_columns": [
            "usage_date",
        ],
    },
    "raw.support_tickets": {
        "filename": "ravenstack_support_tickets.csv",
        "columns": [
            "ticket_id",
            "account_id",
            "submitted_at",
            "closed_at",
            "resolution_time_hours",
            "priority",
            "first_response_time_minutes",
            "satisfaction_score",
            "escalation_flag",
        ],
        "date_columns": [
            "submitted_at",
            "closed_at",
        ],
    },
    "raw.churn_events": {
        "filename": "ravenstack_churn_events.csv",
        "columns": [
            "churn_event_id",
            "account_id",
            "churn_date",
            "reason_code",
            "refund_amount_usd",
            "preceding_upgrade_flag",
            "preceding_downgrade_flag",
            "is_reactivation",
            "feedback_text",
        ],
        "date_columns": [
            "churn_date",
        ],
    },
}


def select_odbc_driver() -> str:
    """Select an installed Microsoft SQL Server ODBC driver."""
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
    """Connect to the local SQL Server database."""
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


def load_source_dataframe(
    filename: str,
    date_columns: list[str],
) -> pd.DataFrame:
    """Read one source CSV and convert its date columns."""
    file_path = RAW_DATA_DIR / filename

    if not file_path.exists():
        raise FileNotFoundError(
            f"Source file not found: {file_path}"
        )

    dataframe = pd.read_csv(
        file_path,
        low_memory=False,
    )

    for column_name in date_columns:
        dataframe[column_name] = pd.to_datetime(
            dataframe[column_name],
            errors="coerce",
        )

    return dataframe


def truncate_raw_tables(
    cursor: pyodbc.Cursor,
) -> None:
    """Remove previously loaded data before a clean reload."""
    truncate_statements = [
        "TRUNCATE TABLE raw.feature_usage;",
        "TRUNCATE TABLE raw.support_tickets;",
        "TRUNCATE TABLE raw.churn_events;",
        "TRUNCATE TABLE raw.subscriptions;",
        "TRUNCATE TABLE raw.accounts;",
    ]

    for statement in truncate_statements:
        cursor.execute(statement)


def load_table(
    cursor: pyodbc.Cursor,
    table_name: str,
    dataframe: pd.DataFrame,
    columns: list[str],
) -> int:
    """Insert one DataFrame into one SQL Server table."""
    missing_columns = [
        column
        for column in columns
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            f"{table_name} is missing columns: "
            f"{missing_columns}"
        )

    column_list = ", ".join(
        f"[{column}]"
        for column in columns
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
    """Return the number of rows in a SQL table."""
    cursor.execute(
        f"SELECT COUNT(*) FROM {table_name};"
    )

    return int(cursor.fetchone()[0])


def main() -> None:
    """Run the complete CSV-to-SQL loading process."""
    connection = create_connection()
    connection.autocommit = False

    reconciliation_records: list[
        dict[str, object]
    ] = []

    try:
        cursor = connection.cursor()

        print("\nConnected successfully.")
        print("Clearing existing raw data...")

        truncate_raw_tables(cursor)

        for table_name, config in TABLE_CONFIGS.items():
            filename = config["filename"]
            columns = config["columns"]
            date_columns = config["date_columns"]

            print(
                f"\nLoading {filename} "
                f"into {table_name}..."
            )

            dataframe = load_source_dataframe(
                filename,
                date_columns,
            )

            csv_row_count = len(dataframe)

            inserted_row_count = load_table(
                cursor,
                table_name,
                dataframe,
                columns,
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
                "One or more table loads failed "
                "row-count reconciliation."
            )

        connection.commit()

        report_path = (
            DOCUMENTATION_DIR
            / "13_sql_raw_load_reconciliation.csv"
        )

        reconciliation.to_csv(
            report_path,
            index=False,
        )

        print("\nRaw SQL load reconciliation:")
        print(
            reconciliation.to_string(
                index=False,
            )
        )

        print(f"\n[CREATED] {report_path}")

        print(
            "\nAll raw CSV tables loaded into "
            "SQL Server successfully."
        )

    except Exception:
        connection.rollback()

        print(
            "\nAn error occurred. The SQL "
            "transaction has been rolled back."
        )

        raise

    finally:
        connection.close()


if __name__ == "__main__":
    main()