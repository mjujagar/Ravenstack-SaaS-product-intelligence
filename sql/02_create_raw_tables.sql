USE B2B_SaaS_Product_Intelligence;
GO

/* =========================================================
   Remove existing raw tables so this script can be rerun
   ========================================================= */

DROP TABLE IF EXISTS raw.feature_usage;
DROP TABLE IF EXISTS raw.support_tickets;
DROP TABLE IF EXISTS raw.churn_events;
DROP TABLE IF EXISTS raw.subscriptions;
DROP TABLE IF EXISTS raw.accounts;
GO


/* =========================================================
   Raw accounts
   Source: ravenstack_accounts.csv
   ========================================================= */

CREATE TABLE raw.accounts
(
    raw_row_id BIGINT IDENTITY(1,1) NOT NULL
        CONSTRAINT PK_raw_accounts PRIMARY KEY,

    account_id VARCHAR(20) NOT NULL,
    account_name NVARCHAR(150) NULL,
    industry NVARCHAR(50) NULL,
    country CHAR(2) NULL,
    signup_date DATE NULL,
    referral_source NVARCHAR(50) NULL,
    plan_tier NVARCHAR(30) NULL,
    seats INT NULL,
    is_trial BIT NULL,
    churn_flag BIT NULL,

    source_file NVARCHAR(255) NOT NULL
        CONSTRAINT DF_raw_accounts_source_file
        DEFAULT ('ravenstack_accounts.csv'),

    loaded_at DATETIME2(0) NOT NULL
        CONSTRAINT DF_raw_accounts_loaded_at
        DEFAULT (SYSDATETIME())
);
GO


/* =========================================================
   Raw subscriptions
   Source: ravenstack_subscriptions.csv
   ========================================================= */

CREATE TABLE raw.subscriptions
(
    raw_row_id BIGINT IDENTITY(1,1) NOT NULL
        CONSTRAINT PK_raw_subscriptions PRIMARY KEY,

    subscription_id VARCHAR(20) NOT NULL,
    account_id VARCHAR(20) NOT NULL,
    start_date DATE NULL,
    end_date DATE NULL,
    plan_tier NVARCHAR(30) NULL,
    seats INT NULL,
    mrr_amount DECIMAL(18,2) NULL,
    arr_amount DECIMAL(18,2) NULL,
    is_trial BIT NULL,
    upgrade_flag BIT NULL,
    downgrade_flag BIT NULL,
    churn_flag BIT NULL,
    billing_frequency NVARCHAR(20) NULL,
    auto_renew_flag BIT NULL,

    source_file NVARCHAR(255) NOT NULL
        CONSTRAINT DF_raw_subscriptions_source_file
        DEFAULT ('ravenstack_subscriptions.csv'),

    loaded_at DATETIME2(0) NOT NULL
        CONSTRAINT DF_raw_subscriptions_loaded_at
        DEFAULT (SYSDATETIME())
);
GO


/* =========================================================
   Raw feature usage
   Source: ravenstack_feature_usage.csv

   usage_id is intentionally not a primary key because the
   source contains duplicated usage identifiers.
   ========================================================= */

CREATE TABLE raw.feature_usage
(
    raw_row_id BIGINT IDENTITY(1,1) NOT NULL
        CONSTRAINT PK_raw_feature_usage PRIMARY KEY,

    usage_id VARCHAR(20) NOT NULL,
    subscription_id VARCHAR(20) NOT NULL,
    usage_date DATE NULL,
    feature_name NVARCHAR(100) NULL,
    usage_count INT NULL,
    usage_duration_secs INT NULL,
    error_count INT NULL,
    is_beta_feature BIT NULL,

    source_file NVARCHAR(255) NOT NULL
        CONSTRAINT DF_raw_feature_usage_source_file
        DEFAULT ('ravenstack_feature_usage.csv'),

    loaded_at DATETIME2(0) NOT NULL
        CONSTRAINT DF_raw_feature_usage_loaded_at
        DEFAULT (SYSDATETIME())
);
GO


/* =========================================================
   Raw support tickets
   Source: ravenstack_support_tickets.csv
   ========================================================= */

CREATE TABLE raw.support_tickets
(
    raw_row_id BIGINT IDENTITY(1,1) NOT NULL
        CONSTRAINT PK_raw_support_tickets PRIMARY KEY,

    ticket_id VARCHAR(20) NOT NULL,
    account_id VARCHAR(20) NOT NULL,
    submitted_at DATETIME2(0) NULL,
    closed_at DATETIME2(0) NULL,
    resolution_time_hours DECIMAL(10,2) NULL,
    priority NVARCHAR(20) NULL,
    first_response_time_minutes INT NULL,
    satisfaction_score TINYINT NULL,
    escalation_flag BIT NULL,

    source_file NVARCHAR(255) NOT NULL
        CONSTRAINT DF_raw_support_tickets_source_file
        DEFAULT ('ravenstack_support_tickets.csv'),

    loaded_at DATETIME2(0) NOT NULL
        CONSTRAINT DF_raw_support_tickets_loaded_at
        DEFAULT (SYSDATETIME())
);
GO


/* =========================================================
   Raw churn events
   Source: ravenstack_churn_events.csv
   ========================================================= */

CREATE TABLE raw.churn_events
(
    raw_row_id BIGINT IDENTITY(1,1) NOT NULL
        CONSTRAINT PK_raw_churn_events PRIMARY KEY,

    churn_event_id VARCHAR(20) NOT NULL,
    account_id VARCHAR(20) NOT NULL,
    churn_date DATE NULL,
    reason_code NVARCHAR(50) NULL,
    refund_amount_usd DECIMAL(18,2) NULL,
    preceding_upgrade_flag BIT NULL,
    preceding_downgrade_flag BIT NULL,
    is_reactivation BIT NULL,
    feedback_text NVARCHAR(1000) NULL,

    source_file NVARCHAR(255) NOT NULL
        CONSTRAINT DF_raw_churn_events_source_file
        DEFAULT ('ravenstack_churn_events.csv'),

    loaded_at DATETIME2(0) NOT NULL
        CONSTRAINT DF_raw_churn_events_loaded_at
        DEFAULT (SYSDATETIME())
);
GO
SELECT
    s.name AS schema_name,
    t.name AS table_name,
    SUM(p.rows) AS current_row_count
FROM sys.tables AS t
INNER JOIN sys.schemas AS s
    ON t.schema_id = s.schema_id
LEFT JOIN sys.partitions AS p
    ON t.object_id = p.object_id
    AND p.index_id IN (0, 1)
WHERE s.name = 'raw'
GROUP BY
    s.name,
    t.name
ORDER BY
    t.name;