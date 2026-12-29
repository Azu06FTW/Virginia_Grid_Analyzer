"""Compare our data with separate sources: EIA's download files, Dominion's own
peaks and airport weather stations. Also work out some totals a second way.
The results are saved in outside_checks.json, for the website's Data health page.

Run with: uv run --group warehouse --env-file .env python warehouse/check_sources.py
"""

import csv
import json
import re
import sys
import time
from collections import defaultdict
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from connection import connect

EIA_FILES = "https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/EIA930_{}_{}.csv"
HALF_YEARS = ("2019_Jan_Jun", "2021_Jul_Dec", "2024_Jan_Jun", "2025_Jan_Jun", "2026_Jan_Jun")
MOST_DIFFERENT = 0.001  # EIA may have corrected a few hours since we collected them

PEAKS = (
    "https://www.dominionenergy.com/legacy/data/elec-transmission/pjm/"
    "domedc_load_submission_hourly_load_metered_monthly_peaks.txt"
)
# Both sources measure the zone, but not in exactly the same way
MOST_PEAK_GAP = 0.02
LEAST_SAME_HOUR = 0.9

EASTERN = ZoneInfo("America/New_York")
CALCULATED_YEAR = 2025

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

RESULTS = Path(__file__).resolve().parent / "outside_checks.json"

Hourly = dict[tuple[str, datetime], float]


@dataclass
class Check:
    """One comparison: details for the terminal, and a sentence for the website."""

    name: str
    passed: bool = True
    result: str = ""
    lines: list[str] = field(default_factory=list)

    def add(self, ok: bool, text: str) -> None:
        self.passed &= ok
        self.lines.append(f"  {'ok  ' if ok else 'FAIL'} {text}")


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


def check_demand(cursor) -> Check:
    jobs = [(kind, half) for half in HALF_YEARS for kind in ("SUBREGION", "BALANCE")]
    with ThreadPoolExecutor(4) as pool:
        files = list(pool.map(lambda job: eia_file(*job), jobs))
    check = Check("Demand against EIA's download files")
    compared = differences = 0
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
        compared += len(both)
        differences += problems
        check.add(
            ok,
            f"{half} {'zones' if kind == 'SUBREGION' else 'PJM  '}:"
            f" {len(both):,} hours compared, {len(different)} different,"
            f" {only_ours} only in ours, {only_theirs} only in the file,"
            f" {estimates} blank in the file",
        )
        for area, hour in sorted(different)[:3]:
            values = f"{ours[(area, hour)]:g}, file {theirs[(area, hour)]:g}"
            check.lines.append(f"       {area} {hour}: {values}")
    check.result = f"{compared:,} hourly values compared, {differences:,} differences"
    return check


def dominion_peaks() -> dict[str, tuple[datetime, float]]:
    """Return the hour (UTC) and size of each month's peak, from Dominion's own file."""
    reply = requests.get(PEAKS, timeout=(10, 60))
    reply.raise_for_status()
    found = {}
    line = re.compile(r'(\d+/\d+/\d{4})\s+(\d\d)00 (EST|EDT)\s+"([\d,.]+)"')
    for text in reply.text.splitlines():
        if match := line.match(text.strip()):  # The two summary lines start with a name instead
            day, hour, zone, size = match.groups()
            date = datetime.strptime(day, "%m/%d/%Y")
            utc = date + timedelta(hours=int(hour) + (4 if zone == "EDT" else 5))
            found[date.strftime("%Y-%m")] = (utc, float(size.replace(",", "")))
    return found


def check_peaks(cursor) -> Check:
    cursor.execute(
        """
        select to_char(hours.date_eastern, 'YYYY-MM') as peak_month,
            demand.hour_utc, demand.demand_mwh
        from GRID.MARTS.FCT_DEMAND as demand
        inner join GRID.MARTS.DIM_DATETIME as hours on hours.hour_utc = demand.hour_utc
        where demand.area = 'DOM' and demand.quality = 'ok'
        qualify row_number() over (
            partition by peak_month order by demand.demand_mwh desc, demand.hour_utc
        ) = 1
        """
    )
    ours = {month: (hour, float(size)) for month, hour, size in cursor.fetchall()}
    theirs = dominion_peaks()
    months = sorted(month for month in theirs if month >= "2019-01")
    check = Check("Monthly peaks against Dominion's own file")
    missing = [month for month in months if month not in ours]
    if missing or not months:
        check.result = f"months missing from our table: {missing or 'all'}"
        check.add(False, check.result)
        return check
    gaps = {month: ours[month][1] / theirs[month][1] - 1 for month in months}
    same_hour = sum(ours[month][0] == theirs[month][0] for month in months)
    worst = max(months, key=lambda month: abs(gaps[month]))
    ok = abs(gaps[worst]) <= MOST_PEAK_GAP and same_hour >= LEAST_SAME_HOUR * len(months)
    check.result = (
        f"{len(months)} months, {same_hour} with the same peak hour,"
        f" {sum(abs(gap) <= 0.01 for gap in gaps.values())} within 1%,"
        f" largest gap {gaps[worst]:+.2%} in {worst}"
    )
    check.add(ok, check.result)
    return check


def check_calculation(cursor) -> Check:
    """Work out DOM's monthly totals from the raw replies in Python, without dbt or our tables."""
    year = CALCULATED_YEAR
    cursor.execute(
        """
        select content:fetched_at::string, content:reply::string
        from GRID.RAW.REPLIES
        where content:dataset = 'pjm_zones'
            and (contains(content:reply::string, %s) or contains(content:reply::string, %s))
        order by content:fetched_at::timestamp_tz, file_name
        """,
        (f'"{year}-', f'"{year + 1}-01-01T'),
    )
    values = {}  # A later fetch replaces an earlier one
    for _, reply in cursor:
        for row in json.loads(reply)["response"]["data"]:
            if row["subba"] == "DOM" and row["value"] is not None:
                values[row["period"]] = int(row["value"])
    python: dict[int, list[int]] = defaultdict(list)
    for period, value in values.items():
        end = datetime.strptime(period, "%Y-%m-%dT%H").replace(tzinfo=UTC)
        start = (end - timedelta(hours=1)).astimezone(EASTERN)
        if start.year == year:
            python[start.month].append(value)
    cursor.execute(
        """
        select hours.month, count(*), sum(demand.demand_mwh), max(demand.demand_mwh)
        from GRID.MARTS.FCT_DEMAND as demand
        inner join GRID.MARTS.DIM_DATETIME as hours on hours.hour_utc = demand.hour_utc
        where demand.area = 'DOM' and demand.demand_mwh is not null and hours.year = %s
        group by hours.month
        """,
        (year,),
    )
    sql = {month: (hours, int(total), int(peak)) for month, hours, total, peak in cursor.fetchall()}
    again = {month: (len(found), sum(found), max(found)) for month, found in python.items()}
    different = [month for month in range(1, 13) if sql.get(month) != again.get(month)]
    ok = not different and len(sql) == 12
    check = Check(f"Dominion's {year} totals, worked out a second way")
    check.result = (
        f"{len(sql)} months, {len(different)} different,"
        f" {sum(total for _, total, _ in sql.values()):,} MWh in the year"
    )
    check.add(ok, check.result)
    return check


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


def check_weather(cursor) -> Check:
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
    check = Check("Temperatures against airport weather stations")
    sizes = []
    for code, city in AIRPORTS.items():
        found = gaps[code]
        if not found:
            check.add(False, f"{city} ({code}): nothing to compare")
            continue
        size = sum(map(abs, found)) / len(found)
        sizes.append(size)
        check.add(
            size < MOST_DEGREES,
            f"{city} ({code}): {len(found):,} hours,"
            f" average gap {size:.1f} F, ours {sum(found) / len(found):+.1f} F",
        )
    if sizes:
        check.result = f"{len(sizes)} cities, largest average gap {max(sizes):.1f} F"
    else:
        check.result = "nothing to compare"
    return check


def main() -> int:
    jobs = (check_demand, check_peaks, check_calculation, check_weather)
    # They mostly wait for other services, so run them at the same time
    with connect() as connection, ThreadPoolExecutor(len(jobs)) as pool:
        checks = list(pool.map(lambda job: job(connection.cursor()), jobs))
    for check in checks:
        print(check.name, *check.lines, sep="\n")
    saved = {
        "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "checks": [
            {"name": check.name, "passed": check.passed, "result": check.result} for check in checks
        ],
    }
    RESULTS.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0 if all(check.passed for check in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
