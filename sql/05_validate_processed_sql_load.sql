USE B2B_SaaS_Product_Intelligence;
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
WHERE s.name IN (
    'trusted',
    'observability'
)
GROUP BY
    s.name,
    t.name
ORDER BY
    s.name,
    t.name;

    sql\05_validate_processed_sql_load.sql