"""Shared parts for calling a public API."""

import time
from collections.abc import Callable
from dataclasses import dataclass, field

import requests

RETRY_STATUSES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 4

Sleep = Callable[[float], None]


class CollectError(Exception):
    """A pull failed or was incomplete."""


@dataclass(frozen=True)
class Page:
    """One reply. Headers are left out because they can hold a key or an email address."""

    url: str
    text: str
    rows: int
    params: list[tuple[str, str]] = field(default_factory=list)


def get(
    session: requests.Session,
    source: str,
    url: str,
    params: list[tuple[str, str]] | None = None,
    headers: dict[str, str] | None = None,
    sleep: Sleep = time.sleep,
) -> requests.Response:
    """Send one request, waiting longer after each temporary failure."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            reply = session.get(url, params=params, headers=headers, timeout=(5, 40))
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
    raise CollectError(f"{source} request failed after {attempt} attempt(s): {problem}")
