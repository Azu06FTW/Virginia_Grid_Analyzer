"""Load history into S3, one month at a time.

A small marker file is saved for each finished month, so running this again continues
where it stopped. A month that failed halfway is fetched again in full.

Run with: uv run --with boto3 --env-file .env python -m collector.history --bucket NAME
"""

import argparse
import calendar
import json
import os
import sys
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from functools import partial
from pathlib import Path
from typing import Any

import requests

from collector import eia, weather
from collector.run import Job, collect
from collector.storage import LocalStore, S3Store, Store

FIRST_MONTH = date(2019, 1, 1)
# Day-ahead temperatures start partway through January 2024
FIRST_DAY_AHEAD_MONTH = date(2024, 2, 1)
WORKERS = 4


def months(first: date, last: date) -> Iterator[date]:
    """Yield the first day of each month, including both ends."""
    month = first.replace(day=1)
    while month <= last:
        yield month
        month = date(month.year + month.month // 12, month.month % 12 + 1, 1)


def marker(dataset: str, month: date) -> str:
    return f"history/{dataset}/{month:%Y-%m}.json"


def month_jobs(session: requests.Session, api_key: str, month: date) -> list[Job]:
    last_day = month.replace(day=calendar.monthrange(month.year, month.month)[1])
    start = datetime(month.year, month.month, 1, 0)
    end = datetime(last_day.year, last_day.month, last_day.day, 23)
    jobs = [
        Job("eia", d.name, partial(eia.fetch_pages, session, d, api_key, start, end))
        for d in eia.DATASETS
    ]
    names = ["temperature_history"]
    if month >= FIRST_DAY_AHEAD_MONTH:
        names.append("temperature_day_ahead")
    jobs += [
        Job("open_meteo", n, partial(weather.fetch_weather_between, session, n, month, last_day))
        for n in names
    ]
    return jobs


def load_month(store: Store, api_key: str, done: set[str], month: date) -> dict[str, Any] | None:
    """Fetch what is not finished for this month. Return the run log, or None if all is done."""
    with requests.Session() as session:
        jobs = [
            job
            for job in month_jobs(session, api_key, month)
            if marker(job.dataset, month) not in done
        ]
        if not jobs:
            return None
        log = collect(store, jobs, kind="history")
    for result in log["results"]:
        if result["status"] == "ok":
            note = {"run_id": log["run_id"], "rows": result["rows"], "files": result["files"]}
            store.save(marker(result["dataset"], month), json.dumps(note).encode())
    return log


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m collector.history", description=__doc__)
    parser.add_argument("--first", type=date.fromisoformat, default=FIRST_MONTH)
    parser.add_argument("--last", type=date.fromisoformat, required=True, help="a finished month")
    place = parser.add_mutually_exclusive_group(required=True)
    place.add_argument("--bucket", help="save to this S3 bucket")
    place.add_argument("--out", type=Path, help="save to this folder")
    args = parser.parse_args()
    if args.last.replace(day=1) >= date.today().replace(day=1):
        parser.error("--last must be a month that is over")
    api_key = os.environ.get("EIA_API_KEY", "").strip()
    if not api_key:
        parser.error("EIA_API_KEY must be set")

    store: Store
    if args.bucket:
        import boto3

        store = S3Store(boto3.client("s3"), args.bucket)
    else:
        store = LocalStore(args.out)
    done = store.names("history/")
    todo = list(months(args.first, args.last))
    failed = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        logs = pool.map(partial(load_month, store, api_key, done), todo)
        for month, log in zip(todo, logs, strict=True):
            if log is None:
                print(f"{month:%Y-%m}: already done", flush=True)
                continue
            rows = sum(r["rows"] for r in log["results"])
            print(f"{month:%Y-%m}: {log['status']}, {rows:,} rows", flush=True)
            for r in log["results"]:
                if r["error"]:
                    failed += 1
                    print(f"  {r['dataset']}: {r['error']}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
