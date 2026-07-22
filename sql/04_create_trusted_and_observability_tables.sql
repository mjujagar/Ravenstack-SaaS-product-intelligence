USE B2B_SaaS_Product_Intelligence;
GO

/* =========================================================
   Drop tables in dependency-safe order
   ========================================================= */

DROP TABLE IF EXISTS trusted.crm_opportunities;
DROP TABLE IF EXISTS trusted.account_expansion_candidates;
DROP TABLE IF EXISTS trusted.account_product_adoption;
DROP TABLE IF EXISTS trusted.account_product_entitlements;
DROP TABLE IF EXISTS trusted.feature_usage;
DROP TABLE IF EXISTS trusted.feature_catalog;
DROP TABLE IF EXISTS trusted.products;
DROP TABLE IF EXISTS trusted.account_churn_reconciliation;

DROP TABLE IF EXISTS observability.pipeline_incidents;
DROP TABLE IF EXISTS observability.pipeline_runs;
DROP TABLE IF EXISTS observability.pipeline_sla_targets;
DROP TABLE IF EXISTS observability.data_quality_exceptions;
GO


/* =========================================================
   Product dimension
   ========================================================= */

CREATE TABLE trusted.products
(
    product_id VARCHAR(10) NOT NULL
        CONSTRAINT PK_trusted_products PRIMARY KEY,

    product_name NVARCHAR(100) NOT NULL,
    product_category NVARCHAR(150) NULL,
    product_description NVARCHAR(500) NULL
);
GO


/* =========================================================
   Feature dimension
   ========================================================= */

CREATE TABLE trusted.feature_catalog
(
    feature_id VARCHAR(10) NOT NULL
        CONSTRAINT PK_trusted_feature_catalog PRIMARY KEY,

    source_feature_name NVARCHAR(100) NOT NULL,
    product_id VARCHAR(10) NOT NULL,
    feature_display_name NVARCHAR(150) NOT NULL,
    feature_category NVARCHAR(100) NULL,
    product_name NVARCHAR(100) NULL,
    product_category NVARCHAR(150) NULL,

    CONSTRAINT FK_feature_catalog_product
        FOREIGN KEY (product_id)
        REFERENCES trusted.products(product_id)
);
GO


/* =========================================================
   Trusted product usage
   ========================================================= */

CREATE TABLE trusted.feature_usage
(
    usage_row_key BIGINT IDENTITY(1,1) NOT NULL
        CONSTRAINT PK_trusted_feature_usage PRIMARY KEY,

    usage_id VARCHAR(30) NOT NULL,
    subscription_id VARCHAR(30) NOT NULL,
    account_id VARCHAR(30) NOT NULL,
    usage_date DATE NOT NULL,
    feature_name NVARCHAR(100) NULL,
    usage_count INT NULL,
    usage_duration_secs INT NULL,
    error_count INT NULL,
    is_beta_feature BIT NULL,

    feature_id VARCHAR(10) NOT NULL,
    product_id VARCHAR(10) NOT NULL,
    feature_display_name NVARCHAR(150) NULL,
    feature_category NVARCHAR(100) NULL,
    product_name NVARCHAR(100) NULL,
    product_category NVARCHAR(150) NULL,

    CONSTRAINT FK_trusted_usage_product
        FOREIGN KEY (product_id)
        REFERENCES trusted.products(product_id),

    CONSTRAINT FK_trusted_usage_feature
        FOREIGN KEY (feature_id)
        REFERENCES trusted.feature_catalog(feature_id)
);
GO


/* =========================================================
   Account-product entitlements
   ========================================================= */

CREATE TABLE trusted.account_product_entitlements
(
    account_id VARCHAR(30) NOT NULL,
    product_id VARCHAR(10) NOT NULL,
    product_name NVARCHAR(100) NULL,
    product_category NVARCHAR(150) NULL,
    entitlement_start_date DATE NULL,
    licensed_seats INT NULL,
    product_mrr DECIMAL(18,2) NULL,
    entitlement_status NVARCHAR(30) NULL,
    entitlement_basis NVARCHAR(100) NULL,
    synthetic_enrichment_flag BIT NULL,

    CONSTRAINT PK_account_product_entitlements
        PRIMARY KEY (account_id, product_id),

    CONSTRAINT FK_entitlement_product
        FOREIGN KEY (product_id)
        REFERENCES trusted.products(product_id)
);
GO


/* =========================================================
   Product-adoption fact table
   ========================================================= */

CREATE TABLE trusted.account_product_adoption
(
    account_id VARCHAR(30) NOT NULL,
    product_id VARCHAR(10) NOT NULL,
    product_name NVARCHAR(100) NULL,
    product_category NVARCHAR(150) NULL,
    entitlement_start_date DATE NULL,
    licensed_seats INT NULL,
    product_mrr DECIMAL(18,2) NULL,
    entitlement_status NVARCHAR(30) NULL,
    entitlement_basis NVARCHAR(100) NULL,
    synthetic_enrichment_flag BIT NULL,

    first_usage_date DATE NULL,
    last_usage_date DATE NULL,
    trusted_usage_rows INT NULL,
    total_usage_count INT NULL,
    total_usage_duration_seconds BIGINT NULL,
    total_error_count INT NULL,
    distinct_features_used INT NULL,

    has_trusted_usage_flag BIT NULL,
    usage_per_licensed_seat DECIMAL(18,4) NULL,
    error_rate_percentage DECIMAL(10,4) NULL,
    days_since_last_usage INT NULL,
    active_last_30_days_flag BIT NULL,
    active_last_90_days_flag BIT NULL,
    adoption_status NVARCHAR(50) NULL,
    underutilised_flag BIT NULL,
    analysis_date DATE NULL,

    CONSTRAINT PK_account_product_adoption
        PRIMARY KEY (account_id, product_id),

    CONSTRAINT FK_adoption_product
        FOREIGN KEY (product_id)
        REFERENCES trusted.products(product_id)
);
GO


/* =========================================================
   Expansion candidate table
   ========================================================= */

CREATE TABLE trusted.account_expansion_candidates
(
    candidate_id BIGINT IDENTITY(1,1) NOT NULL
        CONSTRAINT PK_account_expansion_candidates PRIMARY KEY,

    account_id VARCHAR(30) NOT NULL,
    account_name NVARCHAR(200) NULL,
    industry NVARCHAR(100) NULL,
    country NVARCHAR(10) NULL,
    plan_tier NVARCHAR(30) NULL,
    account_seats INT NULL,
    current_product_count INT NULL,
    current_products NVARCHAR(100) NULL,
    total_product_mrr DECIMAL(18,2) NULL,
    active_product_count INT NULL,
    underutilised_product_count INT NULL,
    average_adoption_weight DECIMAL(10,4) NULL,

    target_product_id VARCHAR(10) NOT NULL,
    target_product_name NVARCHAR(100) NULL,
    target_product_category NVARCHAR(150) NULL,

    account_readiness_score DECIMAL(10,2) NULL,
    target_product_fit_score DECIMAL(10,2) NULL,
    expansion_score DECIMAL(10,2) NULL,
    priority_band NVARCHAR(20) NULL,
    recommendation_reason NVARCHAR(500) NULL,
    synthetic_enrichment_flag BIT NULL,

    CONSTRAINT FK_expansion_target_product
        FOREIGN KEY (target_product_id)
        REFERENCES trusted.products(product_id)
);
GO


/* =========================================================
   Salesforce-style CRM opportunities
   ========================================================= */

CREATE TABLE trusted.crm_opportunities
(
    opportunity_id VARCHAR(30) NOT NULL
        CONSTRAINT PK_crm_opportunities PRIMARY KEY,

    account_id VARCHAR(30) NOT NULL,
    account_name NVARCHAR(200) NULL,
    target_product_id VARCHAR(10) NOT NULL,
    target_product_name NVARCHAR(100) NULL,
    opportunity_type NVARCHAR(50) NULL,
    opportunity_stage NVARCHAR(50) NULL,
    stage_probability_percentage DECIMAL(10,2) NULL,
    opportunity_value DECIMAL(18,2) NULL,
    weighted_pipeline_value DECIMAL(18,2) NULL,
    created_date DATE NULL,
    expected_close_date DATE NULL,
    sales_owner NVARCHAR(100) NULL,
    opportunity_source NVARCHAR(100) NULL,
    expansion_score DECIMAL(10,2) NULL,
    priority_band NVARCHAR(20) NULL,
    synthetic_enrichment_flag BIT NULL,

    CONSTRAINT FK_crm_target_product
        FOREIGN KEY (target_product_id)
        REFERENCES trusted.products(product_id)
);
GO


/* =========================================================
   Churn reconciliation
   ========================================================= */

CREATE TABLE trusted.account_churn_reconciliation
(
    account_id VARCHAR(30) NOT NULL
        CONSTRAINT PK_account_churn_reconciliation PRIMARY KEY,

    account_name NVARCHAR(200) NULL,
    industry NVARCHAR(100) NULL,
    country NVARCHAR(10) NULL,
    signup_date DATE NULL,
    referral_source NVARCHAR(50) NULL,
    plan_tier NVARCHAR(30) NULL,
    seats INT NULL,
    is_trial BIT NULL,
    churn_flag BIT NULL,

    source_churn_flag BIT NULL,
    churn_event_count INT NULL,
    latest_churn_date DATE NULL,
    reactivation_event_count INT NULL,
    has_churn_event_flag BIT NULL,
    churn_status_match_flag BIT NULL
);
GO


/* =========================================================
   Data-quality exceptions
   ========================================================= */

CREATE TABLE observability.data_quality_exceptions
(
    exception_key BIGINT IDENTITY(1,1) NOT NULL
        CONSTRAINT PK_data_quality_exceptions PRIMARY KEY,

    rule_id VARCHAR(20) NULL,
    rule_name NVARCHAR(300) NULL,
    source_table NVARCHAR(100) NULL,
    record_id NVARCHAR(100) NULL,
    severity NVARCHAR(20) NULL,
    issue_description NVARCHAR(1000) NULL,
    resolution_status NVARCHAR(30) NULL
);
GO


/* =========================================================
   Pipeline SLA targets
   ========================================================= */

CREATE TABLE observability.pipeline_sla_targets
(
    pipeline_id VARCHAR(20) NOT NULL
        CONSTRAINT PK_pipeline_sla_targets PRIMARY KEY,

    pipeline_name NVARCHAR(150) NULL,
    source_system NVARCHAR(150) NULL,
    product_id VARCHAR(10) NULL,
    product_name NVARCHAR(100) NULL,
    sla_minutes INT NULL,
    scheduled_hour INT NULL,
    baseline_expected_records INT NULL,
    assigned_team NVARCHAR(100) NULL,
    criticality NVARCHAR(20) NULL,
    synthetic_enrichment_flag BIT NULL
);
GO


/* =========================================================
   Pipeline runs
   ========================================================= */

CREATE TABLE observability.pipeline_runs
(
    pipeline_run_id VARCHAR(30) NOT NULL
        CONSTRAINT PK_pipeline_runs PRIMARY KEY,

    pipeline_id VARCHAR(20) NOT NULL,
    pipeline_name NVARCHAR(150) NULL,
    source_system NVARCHAR(150) NULL,
    product_id VARCHAR(10) NULL,
    product_name NVARCHAR(100) NULL,
    run_date DATE NULL,
    scheduled_start_time DATETIME2(0) NULL,
    actual_start_time DATETIME2(0) NULL,
    actual_end_time DATETIME2(0) NULL,
    start_delay_minutes INT NULL,
    duration_minutes DECIMAL(10,2) NULL,
    sla_minutes INT NULL,
    sla_met_flag BIT NULL,
    expected_records INT NULL,
    processed_records INT NULL,
    record_variance INT NULL,
    record_variance_percentage DECIMAL(10,2) NULL,
    records_rejected INT NULL,
    data_quality_pass_rate DECIMAL(10,2) NULL,
    reconciliation_status NVARCHAR(20) NULL,
    freshness_lag_hours DECIMAL(10,2) NULL,
    freshness_status NVARCHAR(20) NULL,
    run_status NVARCHAR(20) NULL,
    retry_count INT NULL,
    error_type NVARCHAR(100) NULL,
    root_cause_category NVARCHAR(100) NULL,
    error_message NVARCHAR(1000) NULL,
    assigned_team NVARCHAR(100) NULL,
    synthetic_enrichment_flag BIT NULL,

    CONSTRAINT FK_pipeline_runs_pipeline
        FOREIGN KEY (pipeline_id)
        REFERENCES observability.pipeline_sla_targets(pipeline_id)
);
GO


/* =========================================================
   Pipeline incidents
   ========================================================= */

CREATE TABLE observability.pipeline_incidents
(
    incident_id VARCHAR(30) NOT NULL
        CONSTRAINT PK_pipeline_incidents PRIMARY KEY,

    pipeline_run_id VARCHAR(30) NOT NULL,
    pipeline_id VARCHAR(20) NOT NULL,
    pipeline_name NVARCHAR(150) NULL,
    product_id VARCHAR(10) NULL,
    product_name NVARCHAR(100) NULL,
    detected_at DATETIME2(0) NULL,
    severity NVARCHAR(20) NULL,
    incident_status NVARCHAR(20) NULL,
    error_type NVARCHAR(100) NULL,
    root_cause_category NVARCHAR(100) NULL,
    assigned_team NVARCHAR(100) NULL,
    resolution_hours DECIMAL(10,2) NULL,
    resolved_at DATETIME2(0) NULL,
    business_impact NVARCHAR(1000) NULL,
    synthetic_enrichment_flag BIT NULL,

    CONSTRAINT FK_pipeline_incident_run
        FOREIGN KEY (pipeline_run_id)
        REFERENCES observability.pipeline_runs(pipeline_run_id)
);
GO

SELECT
    s.name AS schema_name,
    t.name AS table_name,
    SUM(p.rows) AS row_count
FROM sys.tables AS t
INNER JOIN sys.schemas AS s
    ON t.schema_id = s.schema_id
LEFT JOIN sys.partitions AS p
    ON t.object_id = p.object_id
    AND p.index_id IN (0, 1)
WHERE s.name IN ('trusted', 'observability')
GROUP BY
    s.name,
    t.name
ORDER BY
    s.name,
    t.name;