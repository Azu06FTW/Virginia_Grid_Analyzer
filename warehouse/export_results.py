"""Save the result file that the website's demand chart reads.

Run with: uv run --group warehouse --env-file .env python warehouse/export_results.py
"""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

import snowflake.connector

OUTPUT = Path(__file__).resolve().parent.parent / "website" / "public" / "data" / "demand.json"
AREA = "DOM"
DAYS = 14

QUERY = """
select to_char(hour_utc, 'YYYY-MM-DD"T"HH24:MI"Z"'), demand_mwh
from GRID.MARTS.FCT_DEMAND
where area = %(area)s
qualify hour_utc > dateadd('day', -%(days)s, max(hour_utc) over ())
order by hour_utc
"""


def main() -> None:
    with snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        authenticator="SNOWFLAKE_JWT",
        role="GRID_BUILDER",
        warehouse="GRID_WH",
        login_timeout=60,
    ) as connection:
        found = connection.cursor().execute(QUERY, {"area": AREA, "days": DAYS}).fetchall()
    rows = [{"hour_utc": hour, "demand_mwh": int(demand)} for hour, demand in found]
    if not rows:
        raise SystemExit(f"No demand rows for {AREA}; the old file was kept")
    result = {
        "area": AREA,
        "made_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "data_up_to": rows[-1]["hour_utc"],
        "rows": rows,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result), encoding="utf-8")
    print(f"{OUTPUT.name}: {len(rows)} hours, up to {result['data_up_to']}")


if __name__ == "__main__":
    main()
