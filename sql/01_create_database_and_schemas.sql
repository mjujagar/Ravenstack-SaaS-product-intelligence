USE master;
GO

IF DB_ID('B2B_SaaS_Product_Intelligence') IS NULL
BEGIN
    CREATE DATABASE B2B_SaaS_Product_Intelligence;
END;
GO

USE B2B_SaaS_Product_Intelligence;
GO

USE B2B_SaaS_Product_Intelligence;
GO

IF NOT EXISTS (
    SELECT 1
    FROM sys.schemas
    WHERE name = 'raw'
)
    EXEC('CREATE SCHEMA raw');
GO

IF NOT EXISTS (
    SELECT 1
    FROM sys.schemas
    WHERE name = 'trusted'
)
    EXEC('CREATE SCHEMA trusted');
GO

IF NOT EXISTS (
    SELECT 1
    FROM sys.schemas
    WHERE name = 'analytics'
)
    EXEC('CREATE SCHEMA analytics');
GO

IF NOT EXISTS (
    SELECT 1
    FROM sys.schemas
    WHERE name = 'observability'
)
    EXEC('CREATE SCHEMA observability');
GO
SELECT
    DB_NAME() AS current_database,
    name AS schema_name
FROM sys.schemas
WHERE name IN (
    'raw',
    'trusted',
    'analytics',
    'observability'
)
ORDER BY name;