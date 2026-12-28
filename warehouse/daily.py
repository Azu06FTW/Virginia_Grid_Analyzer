"""Daily job: load new files from S3 into Snowflake, then build and test the tables.

Run with: uv run --group warehouse --env-file .env python warehouse/daily.py [--target prod]
"""

import argparse
import os
import sys
from pathlib import Path

import snowflake.connector
from dbt.cli.main import dbtRunner

FOLDER = Path(__file__).resolve().parent


def load_new_files() -> None:
    """Run load_raw.sql. Snowflake skips files that it has already loaded."""
    with snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        authenticator="SNOWFLAKE_JWT",
        role="GRID_BUILDER",
        warehouse="GRID_WH",
        login_timeout=60,
    ) as connection:
        sql = (FOLDER / "load_raw.sql").read_text(encoding="utf-8")
        for cursor in connection.execute_string(sql, remove_comments=True):
            rows = cursor.fetchall()
            if (cursor.query or "").lstrip().startswith("COPY INTO"):
                loaded = sum(1 for row in rows if len(row) > 1 and row[1] == "LOADED")
                table = cursor.query.split()[2]
                print(f"{table}: {loaded} new files", flush=True)


def build_tables(target: str) -> bool:
    folder = str(FOLDER)
    command = ["build", "--project-dir", folder, "--profiles-dir", folder, "--target", target]
    return dbtRunner().invoke(command).success


def main() -> int:
    parser = argparse.ArgumentParser(description="Load new files, then build and test the tables.")
    parser.add_argument("--target", choices=["dev", "prod"], default="dev")
    target = parser.parse_args().target
    load_new_files()
    return 0 if build_tables(target) else 1  # A failed test makes the whole job fail


if __name__ == "__main__":
    sys.exit(main())
