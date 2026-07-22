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
        AS DECIMAL(18,2)
    ) AS total_usage_duration_hours,

    SUM(error_count) AS total_error_count,

    CAST(
        100.0 * SUM(error_count)
        / NULLIF(SUM(usage_count), 0)
        AS DECIMAL(10,2)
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