"""Download hourly temperatures from Open-Meteo for cities in the DOM zone and wider PJM."""

import time
from collections.abc import Iterator
from datetime import date

import requests

from collector.web import CollectError, Page, Sleep, get

CITIES = {
    # DOM zone
    "Northern Virginia": (38.95, -77.45),
    "Richmond": (37.51, -77.32),
    "Norfolk": (36.90, -76.19),
    # Wider PJM
    "Chicago": (41.98, -87.90),
    "Columbus": (39.99, -82.88),
    "Pittsburgh": (40.49, -80.23),
    "Philadelphia": (39.87, -75.24),
    "Newark": (40.69, -74.17),
    "Baltimore": (39.17, -76.68),
}

# Dataset name: (address, measure)
DATASETS = {
    # Recent temperatures and the current forecast
    "temperature": ("https://api.open-meteo.com/v1/forecast", "temperature_2m"),
    # What was forecast one day earlier, for fair tests of our own forecast
    "temperature_day_ahead": (
        "https://previous-runs-api.open-meteo.com/v1/forecast",
        "temperature_2m_previous_day1",
    ),
    # Past temperatures, back to 2019 and earlier
    "temperature_history": (
        "https://archive-api.open-meteo.com/v1/archive",
        "temperature_2m",
    ),
}
RECENT = ("temperature", "temperature_day_ahead")  # Collected every hour
FORECAST_DAYS = 3


def fetch_weather(
    session: requests.Session, dataset: str, days: int, sleep: Sleep = time.sleep
) -> Iterator[Page]:
    """Yield the past days and the coming ones, for every city."""
    period = [("past_days", str(days)), ("forecast_days", str(FORECAST_DAYS))]
    return _fetch(session, dataset, period, days + FORECAST_DAYS, sleep)


def fetch_weather_between(
    session: requests.Session, dataset: str, first: date, last: date, sleep: Sleep = time.sleep
) -> Iterator[Page]:
    """Yield the days from first to last, for every city."""
    period = [("start_date", first.isoformat()), ("end_date", last.isoformat())]
    return _fetch(session, dataset, period, (last - first).days + 1, sleep)


def _fetch(
    session: requests.Session,
    dataset: str,
    period: list[tuple[str, str]],
    days: int,
    sleep: Sleep,
) -> Iterator[Page]:
    """Yield one reply covering every city, in the order of CITIES."""
    url, measure = DATASETS[dataset]
    params = [
        ("latitude", ",".join(str(lat) for lat, _ in CITIES.values())),
        ("longitude", ",".join(str(lon) for _, lon in CITIES.values())),
        ("hourly", measure),
        ("temperature_unit", "fahrenheit"),
        ("timezone", "GMT"),
        *period,
    ]
    reply = get(session, "Open-Meteo", url, params, sleep=sleep)
    try:
        cities = [city["hourly"] for city in reply.json()]
        hours = [len(set(city["time"])) for city in cities]
        values = [len(city[measure]) for city in cities]
        empty = any(all(v is None for v in city[measure]) for city in cities)
    except (KeyError, TypeError, ValueError):
        raise CollectError(f"{dataset}: Open-Meteo sent a reply in an unexpected form") from None
    yield Page(url, reply.text, sum(values), params)
    expected = [days * 24] * len(CITIES)
    if hours != expected or values != expected:
        raise CollectError(f"{dataset}: some cities or hours are missing")
    if empty:
        raise CollectError(f"{dataset}: a city has no temperatures")
