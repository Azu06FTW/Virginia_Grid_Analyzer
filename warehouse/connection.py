"""Sign in to Snowflake as the script login, using the settings in the environment."""

import os

import snowflake.connector


def connect() -> snowflake.connector.SnowflakeConnection:
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        authenticator="SNOWFLAKE_JWT",
        role="GRID_BUILDER",
        warehouse="GRID_WH",
        login_timeout=60,
    )
