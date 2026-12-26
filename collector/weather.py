"""Download hourly temperatures from Open-Meteo for cities in the DOM zone and wider PJM."""

import time
from collections.abc import Iterator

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
}
FORECAST_DAYS = 3


def fetch_weather(
    session: requests.Session, dataset: str, days: int, sleep: Sleep = time.sleep
) -> Iterator[Page]:
    """Yield one reply covering every city, in the order of CITIES."""
    url, measure = DATASETS[dataset]
    params = [
        ("latitude", ",".join(str(lat) for lat, _ in CITIES.values())),
        ("longitude", ",".join(str(lon) for _, lon in CITIES.values())),
        ("hourly", measure),
        ("temperature_unit", "fahrenheit"),
        ("timezone", "GMT"),
        ("past_days", str(days)),
        ("forecast_days", str(FORECAST_DAYS)),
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
    expected = [(days + FORECAST_DAYS) * 24] * len(CITIES)
    if hours != expected or values != expected:
        raise CollectError(f"{dataset}: some cities or hours are missing")
    if empty:
        raise CollectError(f"{dataset}: a city has no temperatures")
