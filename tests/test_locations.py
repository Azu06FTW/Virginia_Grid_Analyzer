"""Weather replies have no city names, so the warehouse's list must match the collector's."""

import csv
from pathlib import Path

from collector.weather import CITIES

LOCATIONS = Path(__file__).parent.parent / "warehouse" / "seeds" / "locations.csv"


def test_locations_match_the_collector():
    with LOCATIONS.open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert [int(row["city_number"]) for row in rows] == list(range(len(CITIES)))
    found = {row["city"]: (float(row["latitude"]), float(row["longitude"])) for row in rows}
    assert list(found.items()) == list(CITIES.items())
