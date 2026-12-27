"""Download weather alerts for Virginia and North Carolina from the National Weather Service."""

import time
from collections.abc import Iterator
from datetime import datetime

import requests

from collector.web import CollectError, Page, Sleep, get

URL = "https://api.weather.gov/alerts"
MAX_PAGES = 100


def fetch_alerts(
    session: requests.Session, contact: str, start: datetime, sleep: Sleep = time.sleep
) -> Iterator[Page]:
    """Yield every page of alerts since start. Having no alerts is normal."""
    # The service asks each app to say who it is. The address is not saved with the reply.
    headers = {
        "User-Agent": f"virginia-grid-intelligence ({contact})",
        "Accept": "application/geo+json",
    }
    url: str | None = URL
    params = [("area", "VA,NC"), ("start", start.strftime("%Y-%m-%dT%H:%M:%SZ"))]
    followed: set[str] = set()
    for _ in range(MAX_PAGES):
        reply = get(session, "National Weather Service", url, params, headers, sleep)
        try:
            body = reply.json()
            count = len(body["features"])
            next_url = (body.get("pagination") or {}).get("next")
        except (AttributeError, KeyError, TypeError, ValueError):
            raise CollectError("alerts: the reply was in an unexpected form") from None
        yield Page(url, reply.text.replace(contact, "[REMOVED]"), count, params)
        if not count or not next_url:
            return
        if not next_url.startswith(URL + "?"):  # Never send our contact address elsewhere
            raise CollectError("alerts: the next page is at an unexpected address")
        # Alerts with the same time can link to each other in a circle, so stop at a repeated link
        if next_url in followed:
            return
        followed.add(next_url)
        url, params = next_url, []
    raise CollectError(f"alerts: more than {MAX_PAGES} pages")
