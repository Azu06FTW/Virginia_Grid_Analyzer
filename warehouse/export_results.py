"""Save the result files that the website reads.

Run with: uv run --group warehouse --env-file .env python warehouse/export_results.py
"""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

from connection import connect
from health import get_health

FOLDER = Path(__file__).resolve().parent
WEBSITE_DATA = FOLDER.parent / "website" / "public" / "data"
# What dbt wrote about its last run. The Docker image keeps it in another folder.
RUN_RESULTS = Path(os.environ.get("DBT_TARGET_PATH", FOLDER / "target")) / "run_results.json"
OUTSIDE_CHECKS = FOLDER / "outside_checks.json"  # Written by check_sources.py
AREA = "DOM"
DAYS = 14

DEMAND = """
select to_char(hour_utc, 'YYYY-MM-DD"T"HH24:MI"Z"'), demand_mwh
from GRID.MARTS.FCT_DEMAND
where area = %(area)s and quality = 'ok' -- The chart shows a gap for the others
qualify hour_utc > dateadd('day', -%(days)s, max(hour_utc) over ())
order by hour_utc
"""

LAST_FULL_YEAR = """
select max(year) from GRID.MARTS.FCT_DEMAND_BY_YEAR where area = %(area)s and is_full_year
"""

GROWTH = """
select growth.area, region.area_name, region.is_zone,
    average_growth_since_2019, peak_growth_since_2019,
    base_load_growth_since_2019, overnight_growth_since_2019
from GRID.MARTS.FCT_DEMAND_BY_YEAR as growth
inner join GRID.MARTS.DIM_REGION as region on region.area = growth.area
where growth.year = %(year)s
order by growth.area
"""

# Starts after 2019, because the estimate is made from 2019 itself
WEATHER = """
select year(date_eastern) as year, avg(average_mwh), avg(expected_mwh)
from GRID.MARTS.FCT_WEATHER_ADJUSTED_DEMAND
where year > 2019 and year <= %(year)s
group by year
order by year
"""


def save(folder: Path, name: str, result: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    result = {"made_at": datetime.now(UTC).isoformat(timespec="seconds"), **result}
    (folder / name).write_text(json.dumps(result), encoding="utf-8")
    print(f"{name}: saved", flush=True)


def get_demand(cursor) -> dict:
    found = cursor.execute(DEMAND, {"area": AREA, "days": DAYS}).fetchall()
    if not found:
        raise SystemExit(f"No demand rows for {AREA}; the old files were kept")
    rows = [{"hour_utc": hour, "demand_mwh": int(demand)} for hour, demand in found]
    return {"area": AREA, "data_up_to": rows[-1]["hour_utc"], "rows": rows}


def get_growth(cursor) -> dict:
    """Growth from 2019 to the last full year, for every area, and with the weather taken out."""
    year = cursor.execute(LAST_FULL_YEAR, {"area": AREA}).fetchone()[0]
    measures = ("average", "peak", "base_load", "overnight")
    areas = [
        {"area": area, "name": name, "is_zone": is_zone}
        # Empty when an area does not have enough good hours to compare
        | {
            measure: None if value is None else round(float(value), 4)
            for measure, value in zip(measures, values, strict=True)
        }
        for area, name, is_zone, *values in cursor.execute(GROWTH, {"year": year})
    ]
    weather = [
        {"year": int(row_year), "actual_mwh": round(actual), "expected_mwh": round(expected)}
        for row_year, actual, expected in cursor.execute(WEATHER, {"year": year})
    ]
    if not areas or not weather:
        raise SystemExit("No demand growth rows; the old files were kept")
    return {"first_year": 2019, "last_year": int(year), "areas": areas, "weather": weather}


def export_all(folder: Path) -> None:
    with connect() as connection:
        cursor = connection.cursor()
        # Fetch everything before saving anything, so the files always belong together
        results = {
            "demand.json": get_demand(cursor),
            "growth.json": get_growth(cursor),
            "health.json": get_health(cursor, RUN_RESULTS, OUTSIDE_CHECKS),
        }
    for name, result in results.items():
        save(folder, name, result)


if __name__ == "__main__":
    export_all(WEBSITE_DATA)
