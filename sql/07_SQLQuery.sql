USE B2B_SaaS_Product_Intelligence;
GO

CREATE OR ALTER VIEW analytics.vw_product_portfolio_summary
AS
SELECT
    product_id,
    product_name,
    product_category,

    COUNT(DISTINCT account_id) AS entitled_accounts,

    SUM(
        CASE
            WHEN has_trusted_usage_flag = 1 THEN 1
            ELSE 0
        END
    ) AS accounts_with_trusted_usage,

    SUM(
        CASE
            WHEN active_last_30_days_flag = 1 THEN 1
            ELSE 0
        END
    ) AS active_accounts_30d,

    SUM(
        CASE
            WHEN active_last_90_days_flag = 1 THEN 1
            ELSE 0
        END
    ) AS active_accounts_90d,

    SUM(
        CASE
            WHEN underutilised_flag = 1 THEN 1
            ELSE 0
        END
    ) AS underutilised_accounts,

    SUM(licensed_seats) AS total_licensed_seats,

    CAST(
        SUM(product_mrr)
        AS DECIMAL(18,2)
    ) AS product_mrr,

    SUM(total_usage_count) AS total_usage_count,
    SUM(total_error_count) AS total_error_count,

    CAST(
        100.0
        * SUM(
            CASE
                WHEN has_trusted_usage_flag = 1 THEN 1
                ELSE 0
            END
        )
        / NULLIF(COUNT(DISTINCT account_id), 0)
        AS DECIMAL(10,2)
    ) AS adoption_rate_percentage,

    CAST(
        1.0 * SUM(total_usage_count)
        / NULLIF(SUM(licensed_seats), 0)
        AS DECIMAL(18,2)
    ) AS usage_per_licensed_seat,

    CAST(
        100.0 * SUM(total_error_count)
        / NULLIF(SUM(total_usage_count), 0)
        AS DECIMAL(10,2)
    ) AS error_rate_percentage

FROM trusted.account_product_adoption

GROUP BY
    product_id,
    product_name,
    product_category;
GO

USE B2B_SaaS_Product_Intelligence;
GO

SELECT
    TABLE_SCHEMA,
    TABLE_NAME
FROM INFORMATION_SCHEMA.VIEWS
WHERE TABLE_SCHEMA = 'analytics'
  AND TABLE_NAME = 'vw_feature_adoption';
  SELECT TOP 10 *
FROM analytics.vw_feature_adoption
ORDER BY total_usage_count DESC;