"""Work out the figures for the website's Data health page."""

import json
from pathlib import Path
from typing import Any

DAYS = 30

# dbt names its built-in tests after these rules
RULES = {
    "not_null": "No empty values where there must be one",
    "unique": "No repeated entries in the lists of hours, days, areas, cities, fuels and files",
    "relationships": "Every hour, area, city and fuel is a known one",
    "accepted_values": "Every quality mark is a known one",
}
# Our own tests, from the tests folder and the unit tests
OWN_TESTS = {
    "dominion_peaks_match_eia": "Dominion's seasonal peaks are within 1% of the ones EIA published",
    "flagged_demand_is_rare": "Under 0.5% of PJM and Dominion demand values are marked as bad",
    "forecast_and_weather_are_sensible": "Forecasts and temperatures are within possible limits",
    "fuels_add_up_to_total": "The fuels add up to EIA's total, within 2% a month",
    "history_ends_with_current_values": "The newest value of every hour is the one in use",
    "no_missing_hours": "No missing hours, apart from the gaps that EIA itself has",
    "no_repeated_rows": "No hour is counted twice",
    "weather_method_works_on_2019": "The weather comparison is within 5% on days it had not used",
    "only_changed_values_are_kept": "Changed values are recorded, and repeats are not",
}

# Failed runs keep whatever they did collect, so they count as runs
RUNS = f"""
select content:started_at::timestamp_tz as started_at, content:status::string, content:results
from GRID.RAW.RUNS
where coalesce(content:kind::string, 'recent') = 'recent'
    and started_at > dateadd('day', -{DAYS}, current_timestamp())
order by started_at
"""

# Whole hours, up to the last one that is over, in which no run started
MISSED_HOURS = f"""
with started as (
    select distinct date_trunc('hour', convert_timezone('UTC', content:started_at::timestamp_tz)
        ::timestamp_ntz) as hour
    from GRID.RAW.RUNS
    where coalesce(content:kind::string, 'recent') = 'recent'
),

limits as (
    select
        greatest(min(hour), dateadd('day', -{DAYS}, date_trunc('hour', sysdate()))) as first_hour,
        dateadd('hour', -1, date_trunc('hour', sysdate())) as last_hour
    from started
)

select
    datediff('hour', any_value(first_hour), any_value(last_hour)) + 1
    - count_if(started.hour between limits.first_hour and limits.last_hour)
from limits
cross join started
"""

SERIES = """
with found as (
    select iff(area in ('PJM', 'DOM'), area, 'ZONES') as name, area as series, hour_utc,
        quality = 'ok' as is_ok
    from GRID.MARTS.FCT_DEMAND
    union all
    select 'FUELS', fuel_type, hour_utc, quality = 'ok' from GRID.MARTS.FCT_GENERATION
    union all
    select 'FORECAST', area, hour_utc, true from GRID.MARTS.FCT_FORECAST
    union all
    select 'WEATHER', city, hour_utc, true from GRID.MARTS.FCT_WEATHER where not is_forecast
),

each_series as (
    select name, series, max(hour_utc) as last_hour, count(*) as present, count_if(is_ok) as usable,
        datediff('hour', min(hour_utc), max(hour_utc)) + 1 as expected
    from found
    group by name, series
)

select name, to_char(max(last_hour), 'YYYY-MM-DD"T"HH24:MI"Z"'),
    sum(present) / sum(expected), sum(usable) / sum(expected)
from each_series
group by name
"""
SERIES_NAMES = {
    "DOM": "Demand, Dominion's zone",
    "PJM": "Demand, all of PJM",
    "ZONES": "Demand, the other zones",
    "FUELS": "Generation by fuel",
    "FORECAST": "PJM's demand forecast",
    "WEATHER": "Temperatures",
}

REVISIONS = """
select count(*), max(abs(change_percent)),
    to_char(convert_timezone('UTC', max(seen_at)), 'YYYY-MM-DD"T"HH24:MI"Z"')
from GRID.MARTS.FCT_REVISIONS
"""


def summarize_tests(run_results: dict[str, Any]) -> list[dict[str, Any]]:
    """Group dbt's results into plain rules, each with how many tests passed."""
    groups: dict[str, dict[str, Any]] = {}
    for result in run_results["results"]:
        kind, _, name, *rest = result["unique_id"].split(".")
        if kind == "unit_test":
            name = rest[-1]  # The part before it is the model
        elif kind != "test":
            continue
        rule = OWN_TESTS.get(name)
        if rule is None:
            built_in = name.removeprefix("source_")
            rule = next(
                (text for start, text in RULES.items() if built_in.startswith(start)),
                name.replace("_", " ").capitalize(),
            )
        group = groups.setdefault(rule, {"rule": rule, "passed": 0, "total": 0})
        group["total"] += 1
        group["passed"] += result["status"] == "pass"
    return sorted(groups.values(), key=lambda group: (-group["total"], group["rule"]))


def summarize_runs(runs: list[tuple[Any, str, list[dict[str, Any]]]]) -> dict[str, Any]:
    """Count the runs and list the ones where a source failed."""
    problems = [
        {
            "at": started.isoformat(timespec="seconds"),
            "failed": [item["dataset"] for item in results if item["status"] != "ok"],
            "datasets": len(results),
        }
        for started, status, results in runs
        if status != "ok"
    ]
    return {
        "first_at": runs[0][0].isoformat(timespec="seconds"),
        "last_at": runs[-1][0].isoformat(timespec="seconds"),
        "total": len(runs),
        "problems": problems[::-1],
    }


def get_health(cursor, run_results: Path, outside_checks: Path) -> dict[str, Any]:
    tests = summarize_tests(json.loads(run_results.read_text(encoding="utf-8")))
    runs = [
        (started, status, json.loads(results))
        for started, status, results in cursor.execute(RUNS).fetchall()
    ]
    series = {
        name: {"up_to": up_to, "present": float(present), "usable": float(usable)}
        for name, up_to, present, usable in cursor.execute(SERIES)
    }
    if not tests or not runs or series.keys() != SERIES_NAMES.keys():
        raise SystemExit("Some data health figures are missing; the old files were kept")
    missed = cursor.execute(MISSED_HOURS).fetchone()[0]
    changed, largest, last_seen = cursor.execute(REVISIONS).fetchone()
    return {
        "days": DAYS,
        "runs": {**summarize_runs(runs), "missed_hours": int(missed)},
        "series": [{"name": text, **series[name]} for name, text in SERIES_NAMES.items()],
        "tests": tests,
        "revisions": {
            "total": changed,
            "largest_percent": None if largest is None else float(largest),
            "last_seen": last_seen,
        },
        "outside_checks": json.loads(outside_checks.read_text(encoding="utf-8")),
    }
