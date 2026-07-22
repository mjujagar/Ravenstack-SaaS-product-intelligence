
USE B2B_SaaS_Product_Intelligence;
GO

CREATE OR ALTER VIEW analytics.vw_feature_adoption
AS
SELECT
    product_id,
    product_name,
    product_category,
    feature_id,
    feature_display_name,
    feature_category,

    COUNT(*) AS trusted_usage_rows,

    COUNT(DISTINCT account_id) AS active_accounts,

    COUNT(DISTINCT subscription_id) AS active_subscriptions,

    SUM(usage_count) AS total_usage_count,

    CAST(
        SUM(usage_duration_secs) / 3600.0
        AS DECIMAL(18, 2)
    ) AS total_usage_duration_hours,

    SUM(error_count) AS total_error_count,

    CAST(
        100.0 * SUM(error_count)
        / NULLIF(SUM(usage_count), 0)
        AS DECIMAL(10, 2)
    ) AS error_rate_percentage,

    SUM(
        CASE
            WHEN is_beta_feature = 1 THEN 1
            ELSE 0
        END
    ) AS beta_usage_rows,

    MIN(usage_date) AS first_usage_date,

    MAX(usage_date) AS latest_usage_date

FROM trusted.feature_usage

GROUP BY
    product_id,
    product_name,
    product_category,
    feature_id,
    feature_display_name,
    feature_category;
GO

SELECT TOP 10
    *
FROM analytics.vw_feature_adoption
ORDER BY total_usage_count DESC;
GO

USE B2B_SaaS_Product_Intelligence;
GO

CREATE OR ALTER VIEW analytics.vw_customer_360
AS

WITH adoption_summary AS
(
    SELECT
        account_id,

        COUNT(*) AS products_entitled,

        SUM(
            CASE
                WHEN has_trusted_usage_flag = 1 THEN 1
                ELSE 0
            END
        ) AS products_with_usage,

        SUM(
            CASE
                WHEN active_last_90_days_flag = 1 THEN 1
                ELSE 0
            END
        ) AS active_products_90d,

        SUM(
            CASE
                WHEN underutilised_flag = 1 THEN 1
                ELSE 0
            END
        ) AS underutilised_product_count,

        SUM(licensed_seats) AS total_licensed_seats,

        CAST(
            SUM(product_mrr)
            AS DECIMAL(18, 2)
        ) AS total_product_mrr,

        SUM(total_usage_count) AS total_usage_count,
        SUM(total_error_count) AS total_error_count,

        MAX(last_usage_date) AS last_product_usage_date,

        STRING_AGG(
            CAST(product_name AS NVARCHAR(MAX)),
            ', '
        ) WITHIN GROUP (
            ORDER BY product_name
        ) AS entitled_products

    FROM trusted.account_product_adoption

    GROUP BY account_id
),

support_summary AS
(
    SELECT
        account_id,

        COUNT(*) AS total_support_tickets,

        SUM(
            CASE
                WHEN closed_at IS NULL THEN 1
                ELSE 0
            END
        ) AS open_support_tickets,

        SUM(
            CASE
                WHEN escalation_flag = 1 THEN 1
                ELSE 0
            END
        ) AS escalated_tickets,

        CAST(
            AVG(
                CAST(
                    satisfaction_score
                    AS DECIMAL(10, 2)
                )
            )
            AS DECIMAL(10, 2)
        ) AS average_satisfaction_score,

        MAX(submitted_at) AS latest_support_ticket_date

    FROM raw.support_tickets

    GROUP BY account_id
),

opportunity_summary AS
(
    SELECT
        account_id,

        COUNT(*) AS open_opportunity_count,

        CAST(
            SUM(opportunity_value)
            AS DECIMAL(18, 2)
        ) AS total_opportunity_value,

        CAST(
            SUM(weighted_pipeline_value)
            AS DECIMAL(18, 2)
        ) AS weighted_pipeline_value,

        MAX(expansion_score) AS maximum_expansion_score

    FROM trusted.crm_opportunities

    GROUP BY account_id
)

SELECT
    a.account_id,
    a.account_name,
    a.industry,
    a.country,
    a.signup_date,
    a.referral_source,
    a.plan_tier,
    a.seats AS account_seats,
    a.is_trial,
    a.churn_flag,

    ISNULL(ad.products_entitled, 0)
        AS products_entitled,

    ISNULL(ad.products_with_usage, 0)
        AS products_with_usage,

    ISNULL(ad.active_products_90d, 0)
        AS active_products_90d,

    ISNULL(ad.underutilised_product_count, 0)
        AS underutilised_product_count,

    ISNULL(ad.total_licensed_seats, 0)
        AS total_licensed_seats,

    ISNULL(ad.total_product_mrr, 0)
        AS total_product_mrr,

    ISNULL(ad.total_usage_count, 0)
        AS total_usage_count,

    ISNULL(ad.total_error_count, 0)
        AS total_error_count,

    ad.last_product_usage_date,
    ad.entitled_products,

    ISNULL(s.total_support_tickets, 0)
        AS total_support_tickets,

    ISNULL(s.open_support_tickets, 0)
        AS open_support_tickets,

    ISNULL(s.escalated_tickets, 0)
        AS escalated_tickets,

    s.average_satisfaction_score,
    s.latest_support_ticket_date,

    ISNULL(o.open_opportunity_count, 0)
        AS open_opportunity_count,

    ISNULL(o.total_opportunity_value, 0)
        AS total_opportunity_value,

    ISNULL(o.weighted_pipeline_value, 0)
        AS weighted_pipeline_value,

    o.maximum_expansion_score,

    c.source_churn_flag,
    c.has_churn_event_flag,
    c.churn_event_count,
    c.latest_churn_date,
    c.reactivation_event_count,
    c.churn_status_match_flag,

    CASE
        WHEN c.churn_status_match_flag = 0
            THEN 'Data Review'

        WHEN ISNULL(ad.products_with_usage, 0) = 0
            THEN 'Inactive'

        WHEN ISNULL(ad.underutilised_product_count, 0) >= 2
            THEN 'High Adoption Risk'

        WHEN ISNULL(ad.underutilised_product_count, 0) = 1
            THEN 'Needs Adoption Support'

        WHEN
            ISNULL(s.escalated_tickets, 0) > 0
            AND ISNULL(s.average_satisfaction_score, 5) < 3
            THEN 'Support Risk'

        ELSE 'Healthy'
    END AS customer_attention_status

FROM raw.accounts AS a

LEFT JOIN adoption_summary AS ad
    ON a.account_id = ad.account_id

LEFT JOIN support_summary AS s
    ON a.account_id = s.account_id

LEFT JOIN opportunity_summary AS o
    ON a.account_id = o.account_id

LEFT JOIN trusted.account_churn_reconciliation AS c
    ON a.account_id = c.account_id;
GO
SELECT TOP 10
    *
FROM analytics.vw_customer_360
ORDER BY total_product_mrr DESC;
GO

USE B2B_SaaS_Product_Intelligence;
GO

CREATE OR ALTER VIEW analytics.vw_crm_opportunities
AS

WITH analysis_date AS
(
    SELECT
        MAX(analysis_date) AS as_of_date
    FROM trusted.account_product_adoption
)

SELECT
    o.opportunity_id,
    o.account_id,
    o.account_name,

    a.industry,
    a.country,
    a.plan_tier,
    a.seats AS account_seats,

    o.target_product_id,
    o.target_product_name,
    o.opportunity_type,
    o.opportunity_stage,
    o.stage_probability_percentage,
    o.opportunity_value,
    o.weighted_pipeline_value,
    o.created_date,
    o.expected_close_date,
    o.sales_owner,
    o.opportunity_source,
    o.expansion_score,
    o.priority_band,

    d.as_of_date,

    DATEDIFF(
        DAY,
        o.created_date,
        o.expected_close_date
    ) AS planned_sales_cycle_days,

    DATEDIFF(
        DAY,
        d.as_of_date,
        o.expected_close_date
    ) AS days_to_expected_close,

    CASE
        WHEN o.expected_close_date < d.as_of_date
            THEN 'Past Due'

        WHEN DATEDIFF(
            DAY,
            d.as_of_date,
            o.expected_close_date
        ) <= 30
            THEN 'Closing Within 30 Days'

        WHEN DATEDIFF(
            DAY,
            d.as_of_date,
            o.expected_close_date
        ) <= 60
            THEN 'Closing Within 60 Days'

        ELSE 'Longer-Term Pipeline'
    END AS close_timing_status

FROM trusted.crm_opportunities AS o

LEFT JOIN raw.accounts AS a
    ON o.account_id = a.account_id

CROSS JOIN analysis_date AS d;
GO

SELECT TOP 10
    opportunity_id,
    account_name,
    industry,
    target_product_name,
    opportunity_stage,
    opportunity_value,
    weighted_pipeline_value,
    expansion_score,
    priority_band,
    close_timing_status
FROM analytics.vw_crm_opportunities
ORDER BY
    expansion_score DESC,
    opportunity_value DESC;
GO

SELECT
    target_product_name,
    COUNT(*) AS opportunity_count,
    SUM(opportunity_value) AS total_pipeline_value,
    SUM(weighted_pipeline_value) AS weighted_pipeline_value,
    AVG(expansion_score) AS average_expansion_score
FROM analytics.vw_crm_opportunities
GROUP BY target_product_name
ORDER BY total_pipeline_value DESC;
GO

USE B2B_SaaS_Product_Intelligence;
GO

CREATE OR ALTER VIEW analytics.vw_pipeline_monitoring
AS
SELECT
    r.pipeline_run_id,
    r.pipeline_id,
    r.pipeline_name,
    r.source_system,
    r.product_id,
    r.product_name,
    r.run_date,
    r.scheduled_start_time,
    r.actual_start_time,
    r.actual_end_time,
    r.start_delay_minutes,
    r.duration_minutes,
    r.sla_minutes,
    r.sla_met_flag,
    r.expected_records,
    r.processed_records,
    r.record_variance,
    r.record_variance_percentage,
    r.records_rejected,
    r.data_quality_pass_rate,
    r.reconciliation_status,
    r.freshness_lag_hours,
    r.freshness_status,
    r.run_status,
    r.retry_count,
    r.error_type,
    r.root_cause_category,
    r.error_message,
    r.assigned_team,

    i.incident_id,
    i.severity AS incident_severity,
    i.incident_status,
    i.resolution_hours,
    i.resolved_at,
    i.business_impact,

    CASE
        WHEN r.run_status = 'Failed'
            THEN 0

        WHEN r.reconciliation_status = 'Fail'
            THEN 25

        WHEN r.sla_met_flag = 0
            THEN 50

        WHEN r.run_status = 'Warning'
            THEN 75

        ELSE 100
    END AS pipeline_health_score

FROM observability.pipeline_runs AS r

LEFT JOIN observability.pipeline_incidents AS i
    ON r.pipeline_run_id = i.pipeline_run_id;
GO

SELECT TOP 20
    pipeline_run_id,
    pipeline_name,
    product_name,
    run_date,
    run_status,
    sla_met_flag,
    reconciliation_status,
    freshness_status,
    incident_severity,
    incident_status,
    pipeline_health_score
FROM analytics.vw_pipeline_monitoring
ORDER BY
    run_date DESC,
    pipeline_health_score ASC;
GO

SELECT
    pipeline_name,

    COUNT(*) AS total_runs,

    SUM(
        CASE
            WHEN run_status = 'Success' THEN 1
            ELSE 0
        END
    ) AS successful_runs,

    SUM(
        CASE
            WHEN run_status = 'Warning' THEN 1
            ELSE 0
        END
    ) AS warning_runs,

    SUM(
        CASE
            WHEN run_status = 'Failed' THEN 1
            ELSE 0
        END
    ) AS failed_runs,

    CAST(
        100.0 * SUM(
            CASE
                WHEN run_status = 'Success' THEN 1
                ELSE 0
            END
        ) / COUNT(*)
        AS DECIMAL(10,2)
    ) AS pipeline_success_rate,

    CAST(
        100.0 * SUM(
            CASE
                WHEN sla_met_flag = 1 THEN 1
                ELSE 0
            END
        ) / COUNT(*)
        AS DECIMAL(10,2)
    ) AS sla_compliance_rate,

    CAST(
        AVG(pipeline_health_score)
        AS DECIMAL(10,2)
    ) AS average_health_score,

    COUNT(incident_id) AS incident_count

FROM analytics.vw_pipeline_monitoring

GROUP BY pipeline_name

ORDER BY average_health_score ASC;
GO

USE B2B_SaaS_Product_Intelligence;
GO

CREATE OR ALTER VIEW analytics.vw_data_quality_summary
AS
SELECT
    rule_id,
    rule_name,
    source_table,
    severity,
    resolution_status,

    COUNT(*) AS exception_count,

    COUNT(DISTINCT record_id)
        AS affected_record_count

FROM observability.data_quality_exceptions

GROUP BY
    rule_id,
    rule_name,
    source_table,
    severity,
    resolution_status;
GO

SELECT
    rule_id,
    rule_name,
    source_table,
    severity,
    resolution_status,
    exception_count,
    affected_record_count
FROM analytics.vw_data_quality_summary
ORDER BY
    exception_count DESC;
GO

SELECT
    TABLE_SCHEMA AS schema_name,
    TABLE_NAME AS view_name
FROM INFORMATION_SCHEMA.VIEWS
WHERE TABLE_SCHEMA = 'analytics'
ORDER BY TABLE_NAME;
GO

SELECT *
FROM analytics.vw_product_portfolio_summary
ORDER BY product_mrr DESC;
GO