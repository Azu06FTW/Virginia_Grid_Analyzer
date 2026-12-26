"""Download hourly PJM data from the EIA API, one page at a time."""

import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime

import requests

BASE_URL = "https://api.eia.gov/v2/electricity/rto"
PAGE_SIZE = 5000  # The most rows EIA returns per request
MAX_PAGES = 1000
RETRY_STATUSES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 4


class CollectError(Exception):
    """A pull failed or was incomplete."""


@dataclass(frozen=True)
class Dataset:
    name: str
    route: str
    facets: tuple[tuple[str, str], ...]
    # Columns that, with the hour, identify a row. Sorting by them keeps pages stable.
    id_columns: tuple[str, ...]


DATASETS = (
    Dataset(
        "pjm_region",  # D = demand, DF = day-ahead forecast, NG = total generation
        "region-data",
        (("respondent", "PJM"), ("type", "D"), ("type", "DF"), ("type", "NG")),
        ("respondent", "type"),
    ),
    Dataset("pjm_fuel", "fuel-type-data", (("respondent", "PJM"),), ("respondent", "fueltype")),
    Dataset("pjm_zones", "region-sub-ba-data", (("parent", "PJM"),), ("parent", "subba")),
)


@dataclass(frozen=True)
class Page:
    url: str
    params: list[tuple[str, str]]
    text: str
    rows: int


def build_params(
    dataset: Dataset, start: datetime, end: datetime | None, offset: int
) -> list[tuple[str, str]]:
    params = [("frequency", "hourly"), ("data[0]", "value")]
    params += [(f"facets[{name}][]", value) for name, value in dataset.facets]
    params.append(("start", start.strftime("%Y-%m-%dT%H")))
    if end:
        params.append(("end", end.strftime("%Y-%m-%dT%H")))
    for i, column in enumerate(("period", *dataset.id_columns)):
        params += [(f"sort[{i}][column]", column), (f"sort[{i}][direction]", "asc")]
    return params + [("offset", str(offset)), ("length", str(PAGE_SIZE))]


def _get(
    session: requests.Session,
    url: str,
    params: list[tuple[str, str]],
    api_key: str,
    sleep: Callable[[float], None],
) -> requests.Response:
    """Send one request, waiting longer after each temporary failure."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            # The key goes in a header so it never appears in a URL, log or error.
            reply = session.get(url, params=params, headers={"X-Api-Key": api_key}, timeout=(5, 40))
            if reply.status_code == 200:
                return reply
            problem = f"HTTP {reply.status_code}"
            temporary = reply.status_code in RETRY_STATUSES
        except (requests.ConnectionError, requests.Timeout) as error:
            problem = type(error).__name__
            temporary = True
        if not temporary:
            break
        if attempt < MAX_ATTEMPTS:
            sleep(2**attempt)
    raise CollectError(f"EIA request failed after {attempt} attempt(s): {problem}")


def fetch_pages(
    session: requests.Session,
    dataset: Dataset,
    api_key: str,
    start: datetime,
    end: datetime | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> Iterator[Page]:
    """Yield every page, then fail if the rows do not match the total EIA reports."""
    url = f"{BASE_URL}/{dataset.route}/data/"
    received = 0
    seen: set[tuple[str, ...]] = set()
    for _ in range(MAX_PAGES):
        params = build_params(dataset, start, end, received)
        reply = _get(session, url, params, api_key, sleep)
        try:
            body = reply.json()["response"]
            total, rows = int(body["total"]), body["data"]
            keys = [(row["period"], *(row[c] for c in dataset.id_columns)) for row in rows]
        except (KeyError, TypeError, ValueError):
            raise CollectError(f"{dataset.name}: EIA sent a reply in an unexpected form") from None
        yield Page(url, params, reply.text.replace(api_key, "[REMOVED]"), len(rows))
        received += len(rows)
        seen.update(keys)
        if received >= total or not rows:
            break
    if received == 0:
        raise CollectError(f"{dataset.name}: EIA returned no rows")
    if received != total or len(seen) != total:
        raise CollectError(
            f"{dataset.name}: EIA reported {total} rows, "
            f"but {received} arrived and {len(seen)} were unique"
        )
