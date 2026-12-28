"""Run one collection: fetch each dataset, save every reply, then save a run log."""

import uuid
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any

import requests

from collector import eia, weather
from collector.alerts import fetch_alerts
from collector.storage import Store, pack
from collector.web import CollectError, Page


@dataclass(frozen=True)
class Job:
    source: str
    dataset: str
    fetch: Callable[[], Iterator[Page]]


def _now() -> datetime:
    return datetime.now(UTC)


def build_jobs(api_key: str, contact: str, days: int, alert_hours: int) -> list[Job]:
    session = requests.Session()
    now = _now()
    start = now - timedelta(days=days)
    jobs = [
        Job("eia", d.name, partial(eia.fetch_pages, session, d, api_key, start))
        for d in eia.DATASETS
    ]
    jobs += [
        Job("open_meteo", name, partial(weather.fetch_weather, session, name, days))
        for name in weather.RECENT
    ]
    alerts_start = now - timedelta(hours=alert_hours)
    jobs.append(Job("nws", "alerts", partial(fetch_alerts, session, contact, alerts_start)))
    return jobs


def collect(store: Store, jobs: Sequence[Job], kind: str = "recent") -> dict[str, Any]:
    """Return the run log. One dataset failing does not stop the others."""
    started = _now()
    run_id = uuid.uuid4().hex
    results = []
    for job in jobs:
        result: dict[str, Any] = {
            "source": job.source,
            "dataset": job.dataset,
            "status": "ok",
            "files": 0,
            "rows": 0,
            "error": None,
        }
        try:
            for number, page in enumerate(job.fetch(), start=1):
                fetched = _now()
                key = (
                    f"raw/{job.source}/{job.dataset}/{fetched:%Y-%m-%d}/"
                    f"{fetched:%Y%m%dT%H%M%SZ}_{run_id}_{number:04d}.json.gz"
                )
                record = {
                    "source": job.source,
                    "dataset": job.dataset,
                    "run_id": run_id,
                    "fetched_at": fetched.isoformat(),
                    "request": {"url": page.url, "params": page.params},
                    "reply": page.text,
                }
                store.save(key, pack(record))
                result["files"] += 1
                result["rows"] += page.rows
        except CollectError as error:
            result.update(status="failed", error=str(error))
        except Exception as error:  # Keep going, but record only the type in case of private text
            result.update(status="failed", error=f"Unexpected {type(error).__name__}")
        results.append(result)

    log = {
        "run_id": run_id,
        "kind": kind,  # "recent" or "history"
        "started_at": started.isoformat(),
        "finished_at": _now().isoformat(),
        "status": "ok" if all(r["status"] == "ok" for r in results) else "failed",
        "results": results,
    }
    store.save(f"runs/{started:%Y-%m-%d}/{started:%Y%m%dT%H%M%SZ}_{run_id}.json.gz", pack(log))
    return log
