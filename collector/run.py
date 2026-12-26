"""Run one collection: fetch each dataset, save every reply, then save a run log."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import requests

from collector.eia import DATASETS, CollectError, Dataset, fetch_pages
from collector.storage import Store, pack


def _now() -> datetime:
    return datetime.now(UTC)


def collect(
    store: Store,
    api_key: str,
    days: int = 3,
    datasets: Sequence[Dataset] = DATASETS,
    session: requests.Session | None = None,
) -> dict[str, Any]:
    """Return the run log. One dataset failing does not stop the others."""
    session = session or requests.Session()
    started = _now()
    run_id = uuid.uuid4().hex
    results = []
    for dataset in datasets:
        result: dict[str, Any] = {
            "source": "eia",
            "dataset": dataset.name,
            "status": "ok",
            "files": 0,
            "rows": 0,
            "error": None,
        }
        try:
            pages = fetch_pages(session, dataset, api_key, started - timedelta(days=days))
            for number, page in enumerate(pages, start=1):
                fetched = _now()
                key = (
                    f"raw/eia/{dataset.name}/{fetched:%Y-%m-%d}/"
                    f"{fetched:%Y%m%dT%H%M%SZ}_{run_id}_{number:04d}.json.gz"
                )
                record = {
                    "source": "eia",
                    "dataset": dataset.name,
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
        "started_at": started.isoformat(),
        "finished_at": _now().isoformat(),
        "days_requested": days,
        "status": "ok" if all(r["status"] == "ok" for r in results) else "failed",
        "results": results,
    }
    store.save(f"runs/{started:%Y-%m-%d}/{started:%Y%m%dT%H%M%SZ}_{run_id}.json.gz", pack(log))
    return log
