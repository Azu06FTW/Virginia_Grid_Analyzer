-- A separate login for testing pull requests. Run it once as the account owner, in Snowsight.
-- Replace <PUBLIC_KEY> with the CI public key. Never put the private key here.
-- It can read the raw data and build test tables in its own database.
-- It has no access to the real tables. Safe to run again.

USE ROLE ACCOUNTADMIN;

-- 1. A database for test copies only.
CREATE DATABASE IF NOT EXISTS GRID_CI DATA_RETENTION_TIME_IN_DAYS = 0;

-- 2. A role that can build in that database and only read the raw replies.
CREATE ROLE IF NOT EXISTS GRID_CI;
GRANT USAGE ON WAREHOUSE GRID_WH TO ROLE GRID_CI;
GRANT USAGE, CREATE SCHEMA ON DATABASE GRID_CI TO ROLE GRID_CI;
GRANT USAGE ON DATABASE GRID TO ROLE GRID_CI;
GRANT USAGE ON SCHEMA GRID.RAW TO ROLE GRID_CI;
GRANT SELECT ON TABLE GRID.RAW.REPLIES TO ROLE GRID_CI;
GRANT ROLE GRID_CI TO ROLE SYSADMIN;

-- 3. A login with no password. It signs in with its own key file.
CREATE USER IF NOT EXISTS GRID_CI_SERVICE TYPE = SERVICE;
ALTER USER GRID_CI_SERVICE SET
    DEFAULT_ROLE = GRID_CI
    DEFAULT_WAREHOUSE = GRID_WH
    RSA_PUBLIC_KEY = '<PUBLIC_KEY>';
GRANT ROLE GRID_CI TO USER GRID_CI_SERVICE;

-- 4. Check the result: this list should show SELECT on REPLIES, and nothing on MARTS.
SHOW GRANTS TO ROLE GRID_CI;
