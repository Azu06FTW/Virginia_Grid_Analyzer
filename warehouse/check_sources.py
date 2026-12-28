"""Compare our data with separate sources: EIA's download files and airport weather stations.

Run with: uv run --group warehouse --env-file .env python warehouse/check_sources.py
"""

import csv
import sys
import time
from collections import defaultdict
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import requests
from connection import connect

EIA_FILES = "https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/EIA930_{}_{}.csv"
HALF_YEARS = ("2019_Jan_Jun", "2021_Jul_Dec", "2024_Jan_Jun", "2025_Jan_Jun", "2026_Jan_Jun")
MOST_DIFFERENT = 0.001  # EIA may have corrected a few hours since we collected them

STATIONS = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
# In the order of collector/weather.py, which is the order of the saved replies
AIRPORTS = {
    "IAD": "Northern Virginia",
    "RIC": "Richmond",
    "ORF": "Norfolk",
    "ORD": "Chicago",
    "CMH": "Columbus",
    "PIT": "Pittsburgh",
    "PHL": "Philadelphia",
    "EWR": "Newark",
    "BWI": "Baltimore",
}
WEATHER_MONTHS = ((2019, 1), (2019, 7), (2022, 1), (2022, 7), (2025, 1), (2025, 7))
WAITS = (0, 15, 30, 45)  # Seconds; the station service limits how fast we may ask
MOST_DEGREES = 3.0  # Fahrenheit, on average

Hourly = dict[tuple[str, datetime], float]


def read_csv(url: str, params: list[tuple[str, str]] | None = None) -> Iterator[dict[str, str]]:
    for wait in WAITS:
        time.sleep(wait)
        reply = requests.get(url, params=params, stream=True, timeout=(10, 120))
        if reply.status_code != 429:  # 429 means "slow down"
            break
        reply.close()
    with reply:
        reply.raise_for_status()
        reply.encoding = "utf-8-sig"
        yield from csv.DictReader(line for line in reply.iter_lines(decode_unicode=True) if line)


def eia_file(kind: str, half_year: str) -> tuple[Hourly, set[tuple[str, datetime]]]:
    """Return the reported values and the hours left blank.

    PJM's total comes from the BALANCE files, and its zones from the SUBREGION files.
    """
    found: Hourly = {}
    blank = set()
    for row in read_csv(EIA_FILES.format(kind, half_year)):
        if row["Balancing Authority"] == "PJM":
            hour = datetime.strptime(row["UTC Time at End of Hour"], "%m/%d/%Y %I:%M:%S %p")
            key = (row.get("Sub-Region", "PJM"), hour)
            value = row["Demand (MW)"].replace(",", "")
            if value:
                found[key] = float(value)
            else:
                blank.add(key)
    return found, blank


def check_demand(cursor) -> bool:
    jobs = [(kind, half) for half in HALF_YEARS for kind in ("SUBREGION", "BALANCE")]
    with ThreadPoolExecutor(4) as pool:
        files = list(pool.map(lambda job: eia_file(*job), jobs))
    passed = True
    print("Demand: our table against EIA's download files")
    for (kind, half), (theirs, blank) in zip(jobs, files, strict=True):
        hours = [hour for _, hour in theirs]
        cursor.execute(
            "select area, hour_utc, demand_mwh from GRID.MARTS.FCT_DEMAND"
            " where hour_utc between %s and %s and (area = 'PJM') = %s and demand_mwh is not null",
            (min(hours), max(hours), kind == "BALANCE"),
        )
        ours = {(area, hour): float(value) for area, hour, value in cursor.fetchall()}
        both = ours.keys() & theirs.keys()
        different = [key for key in both if ours[key] != theirs[key]]
        # EIA's service can hold an estimate for an hour that its file leaves blank
        estimates = len(ours.keys() & blank)
        only_ours = len(ours.keys() - both - blank)
        only_theirs = len(theirs.keys() - both)
        problems = len(different) + only_ours + only_theirs
        ok = problems <= MOST_DIFFERENT * len(theirs)
        passed &= ok
        print(
            f"  {'ok  ' if ok else 'FAIL'} {half} {'zones' if kind == 'SUBREGION' else 'PJM  '}:"
            f" {len(both):,} hours compared, {len(different)} different,"
            f" {only_ours} only in ours, {only_theirs} only in the file,"
            f" {estimates} blank in the file"
        )
        for area, hour in sorted(different)[:3]:
            print(f"       {area} {hour}: {ours[(area, hour)]:g}, file {theirs[(area, hour)]:g}")
    return passed


def station_temperatures(year: int, month: int) -> Hourly:
    """Airports report a few minutes before each hour, so use the nearest full hour."""
    start = datetime(year, month, 1)
    end = (start + timedelta(days=32)).replace(day=1)
    params = [("station", station) for station in AIRPORTS]
    params += [("data", "tmpf"), ("tz", "Etc/UTC"), ("format", "onlycomma"), ("report_type", "3")]
    params += [("missing", "empty"), ("latlon", "no")]
    for number, day in ((1, start), (2, end)):
        params += [(f"year{number}", str(day.year)), (f"month{number}", str(day.month))]
        params.append((f"day{number}", str(day.day)))
    found: Hourly = {}
    for row in read_csv(STATIONS, params):
        seen = datetime.strptime(row["valid"], "%Y-%m-%d %H:%M")
        hour = (seen + timedelta(minutes=30)).replace(minute=0)
        if row["tmpf"] and abs(seen - hour) <= timedelta(minutes=15):
            found[(row["station"], hour)] = float(row["tmpf"])
    return found


def check_weather(cursor) -> bool:
    gaps: dict[str, list[float]] = defaultdict(list)
    codes = list(AIRPORTS)
    for year, month in WEATHER_MONTHS:
        theirs = station_temperatures(year, month)
        cursor.execute(
            """
            select city.index, to_timestamp_ntz(hour.value::string, 'YYYY-MM-DD"T"HH24:MI'),
                city.value:hourly:temperature_2m[hour.index]::float
            from GRID.RAW.REPLIES,
                lateral flatten(input => parse_json(content:reply::string)) as city,
                lateral flatten(input => city.value:hourly:time) as hour
            where content:dataset = 'temperature_history'
                and hour.value::string like %s
            """,
            (f"{year}-{month:02d}-%",),
        )
        for index, hour, degrees in cursor.fetchall():
            key = (codes[index], hour)
            if degrees is not None and key in theirs:
                gaps[codes[index]].append(degrees - theirs[key])
    passed = True
    print("Weather: our temperatures against airport stations")
    for code, city in AIRPORTS.items():
        found = gaps[code]
        if not found:
            print(f"  FAIL {city} ({code}): nothing to compare")
            passed = False
            continue
        size = sum(map(abs, found)) / len(found)
        ok = size < MOST_DEGREES
        passed &= ok
        print(
            f"  {'ok  ' if ok else 'FAIL'} {city} ({code}): {len(found):,} hours,"
            f" average gap {size:.1f} F, ours {sum(found) / len(found):+.1f} F"
        )
    return passed


def main() -> int:
    with connect() as connection:
        cursor = connection.cursor()
        results = [check_demand(cursor), check_weather(cursor)]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
