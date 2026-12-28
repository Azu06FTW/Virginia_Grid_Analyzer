"""Save the result file that the website's demand chart reads.

Run with: uv run --group warehouse --env-file .env python warehouse/export_results.py
"""

import json
from datetime import UTC, datetime
from pathlib import Path

from connection import connect

WEBSITE_DATA = Path(__file__).resolve().parent.parent / "website" / "public" / "data"
AREA = "DOM"
DAYS = 14

QUERY = """
select to_char(hour_utc, 'YYYY-MM-DD"T"HH24:MI"Z"'), demand_mwh
from GRID.MARTS.FCT_DEMAND
where area = %(area)s and quality = 'ok' -- The chart shows a gap for the others
qualify hour_utc > dateadd('day', -%(days)s, max(hour_utc) over ())
order by hour_utc
"""


def export_demand(folder: Path) -> None:
    with connect() as connection:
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
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "demand.json").write_text(json.dumps(result), encoding="utf-8")
    print(f"demand.json: {len(rows)} hours, up to {result['data_up_to']}")


if __name__ == "__main__":
    export_demand(WEBSITE_DATA)
