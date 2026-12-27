-- One-time Snowflake setup. Run it as the account owner, in a SQL file in Snowsight.
-- Replace <PUBLIC_KEY> with the project's public key. Never put the private key here.
-- Safe to run again: it keeps what exists and sets the settings back to these values.

USE ROLE ACCOUNTADMIN;

-- 1. Spending limit: stop all warehouses after 20 credits in a month.
-- It covers the whole account, including the warehouse that came with the trial.
CREATE RESOURCE MONITOR IF NOT EXISTS GRID_MONITOR WITH
    CREDIT_QUOTA = 20
    FREQUENCY = MONTHLY
    START_TIMESTAMP = IMMEDIATELY
    TRIGGERS ON 80 PERCENT DO NOTIFY
             ON 100 PERCENT DO SUSPEND;
ALTER ACCOUNT SET RESOURCE_MONITOR = GRID_MONITOR;

-- 2. The computer that runs the SQL: smallest size, sleeps after 60 idle seconds.
CREATE WAREHOUSE IF NOT EXISTS GRID_WH
    WAREHOUSE_SIZE = XSMALL
    INITIALLY_SUSPENDED = TRUE;
ALTER WAREHOUSE GRID_WH SET
    WAREHOUSE_SIZE = XSMALL
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    STATEMENT_TIMEOUT_IN_SECONDS = 1800;

-- 3. The place where the tables live.
CREATE DATABASE IF NOT EXISTS GRID;

-- 4. A role that can run SQL and build tables in this database, and nothing else.
-- The link to S3 is made by the account owner, so the role cannot create links itself.
CREATE ROLE IF NOT EXISTS GRID_BUILDER;
GRANT USAGE ON WAREHOUSE GRID_WH TO ROLE GRID_BUILDER;
GRANT USAGE, CREATE SCHEMA ON DATABASE GRID TO ROLE GRID_BUILDER;
GRANT ROLE GRID_BUILDER TO ROLE SYSADMIN; -- Lets the owner see everything it makes

-- 5. A login for scripts. It has no password and signs in with a key file.
CREATE USER IF NOT EXISTS GRID_SERVICE TYPE = SERVICE;
ALTER USER GRID_SERVICE SET
    DEFAULT_ROLE = GRID_BUILDER
    DEFAULT_WAREHOUSE = GRID_WH
    RSA_PUBLIC_KEY = '<PUBLIC_KEY>';
GRANT ROLE GRID_BUILDER TO USER GRID_SERVICE;

-- 6. Check the result.
SHOW RESOURCE MONITORS;
SHOW WAREHOUSES;
SHOW GRANTS TO ROLE GRID_BUILDER;
SHOW GRANTS TO USER GRID_SERVICE;

-- 7. Show the account details needed to connect. None of these are secret.
SELECT CURRENT_ORGANIZATION_NAME() || '-' || CURRENT_ACCOUNT_NAME() AS account_identifier,
       CURRENT_REGION() AS region;
