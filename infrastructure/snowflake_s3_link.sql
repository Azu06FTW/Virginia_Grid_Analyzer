-- One-time link from Snowflake to the S3 bucket. Run it as the account owner, in Snowsight.
-- Replace <AWS_ACCOUNT_ID> and <BUCKET>. No AWS key or password is needed.
-- The link starts working once the AWS role below exists and trusts Snowflake.

USE ROLE ACCOUNTADMIN;

-- 1. Create the link. Snowflake will ask AWS for this read-only role each time it reads files.
CREATE STORAGE INTEGRATION IF NOT EXISTS GRID_S3
    TYPE = EXTERNAL_STAGE
    STORAGE_PROVIDER = 'S3'
    ENABLED = TRUE
    STORAGE_AWS_ROLE_ARN = 'arn:aws:iam::<AWS_ACCOUNT_ID>:role/virginia-grid-snowflake-read'
    STORAGE_ALLOWED_LOCATIONS = ('s3://<BUCKET>/raw/', 's3://<BUCKET>/runs/');

-- 2. Let the script login use the link. It still cannot create or change links.
GRANT USAGE ON INTEGRATION GRID_S3 TO ROLE GRID_BUILDER;

-- 3. Show the spending limit, to confirm that it covers the whole account.
SHOW RESOURCE MONITORS;
