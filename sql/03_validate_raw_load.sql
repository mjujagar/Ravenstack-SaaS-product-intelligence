USE B2B_SaaS_Product_Intelligence;
GO

SELECT
    'raw.accounts' AS table_name,
    COUNT(*) AS row_count
FROM raw.accounts

UNION ALL

SELECT
    'raw.subscriptions',
    COUNT(*)
FROM raw.subscriptions

UNION ALL

SELECT
    'raw.feature_usage',
    COUNT(*)
FROM raw.feature_usage

UNION ALL

SELECT
    'raw.support_tickets',
    COUNT(*)
FROM raw.support_tickets

UNION ALL

SELECT
    'raw.churn_events',
    COUNT(*)
FROM raw.churn_events;


SELECT
      (SELECT COUNT(*) FROM raw.accounts)
    + (SELECT COUNT(*) FROM raw.subscriptions)
    + (SELECT COUNT(*) FROM raw.feature_usage)
    + (SELECT COUNT(*) FROM raw.support_tickets)
    + (SELECT COUNT(*) FROM raw.churn_events)
      AS total_raw_rows;

      SELECT
    usage_id,
    COUNT(*) AS occurrence_count
FROM raw.feature_usage
GROUP BY usage_id
HAVING COUNT(*) > 1
ORDER BY occurrence_count DESC, usage_id;