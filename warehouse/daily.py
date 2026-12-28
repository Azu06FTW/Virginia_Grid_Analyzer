"""Daily job: load new files into Snowflake, build and test the tables, then save the results.

Run with: uv run --group warehouse --env-file .env python warehouse/daily.py
Add --target prod --export FOLDER to update the real tables and save the results.
"""

import argparse
import sys
from pathlib import Path

from connection import connect
from dbt.cli.main import dbtRunner
from export_results import export_demand

FOLDER = Path(__file__).resolve().parent


def load_new_files() -> None:
    """Run load_raw.sql. Snowflake skips files that it has already loaded."""
    with connect() as connection:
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
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--target", choices=["dev", "prod"], default="dev")
    parser.add_argument("--export", type=Path, help="save the website's result files here")
    options = parser.parse_args()
    if options.export and options.target != "prod":
        parser.error("--export reads the production tables, so it needs --target prod")

    load_new_files()
    if not build_tables(options.target):
        return 1  # A failed test stops the job, so no new results are saved
    if options.export:
        export_demand(options.export)
    return 0


if __name__ == "__main__":
    sys.exit(main())
