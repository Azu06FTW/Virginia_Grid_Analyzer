import json
from datetime import date

import pytest

from collector import history
from collector.run import Job
from collector.storage import LocalStore
from collector.web import CollectError, Page

MONTH = date(2024, 2, 1)


def good():
    yield Page("https://example.com", "{}", 5)


def bad():
    yield Page("https://example.com", "{}", 5)
    raise CollectError("stopped halfway")


@pytest.fixture
def store(tmp_path):
    return LocalStore(tmp_path)


def use_jobs(monkeypatch, *jobs):
    monkeypatch.setattr(history, "month_jobs", lambda *_: list(jobs))


def test_months_cross_the_new_year():
    assert list(history.months(date(2019, 11, 1), date(2020, 2, 29))) == [
        date(2019, 11, 1),
        date(2019, 12, 1),
        date(2020, 1, 1),
        date(2020, 2, 1),
    ]


def test_a_finished_month_is_not_fetched_again(monkeypatch, store):
    use_jobs(monkeypatch, Job("eia", "a", good))
    assert history.load_month(store, "key", store.names("history/"), MONTH)["status"] == "ok"
    assert store.names("history/") == {"history/a/2024-02.json"}
    assert history.load_month(store, "key", store.names("history/"), MONTH) is None


def test_only_the_failed_part_is_fetched_again(monkeypatch, store):
    use_jobs(monkeypatch, Job("eia", "a", good), Job("eia", "b", bad))
    log = history.load_month(store, "key", set(), MONTH)
    assert log["status"] == "failed"
    assert store.names("history/") == {"history/a/2024-02.json"}

    use_jobs(monkeypatch, Job("eia", "a", bad), Job("eia", "b", good))
    log = history.load_month(store, "key", store.names("history/"), MONTH)
    assert [r["dataset"] for r in log["results"]] == ["b"]
    assert log["status"] == "ok"
    assert log["kind"] == "history"


def test_a_month_covers_its_last_hour_and_day_ahead_starts_in_2024(monkeypatch):
    asked = {}

    def fake(session, dataset, api_key, start, end):
        asked[dataset.name] = (start.isoformat(), end.isoformat())
        return iter(())

    monkeypatch.setattr(history.eia, "fetch_pages", fake)
    jobs = history.month_jobs(None, "key", MONTH)
    jobs[0].fetch()
    assert asked["pjm_region"] == ("2024-02-01T00:00:00", "2024-02-29T23:00:00")
    assert "temperature_day_ahead" in [j.dataset for j in jobs]
    early = [j.dataset for j in history.month_jobs(None, "key", date(2024, 1, 1))]
    assert "temperature_history" in early and "temperature_day_ahead" not in early


def test_marker_is_plain_json(monkeypatch, store, tmp_path):
    use_jobs(monkeypatch, Job("eia", "a", good))
    history.load_month(store, "key", set(), MONTH)
    note = json.loads((tmp_path / "history/a/2024-02.json").read_text())
    assert (note["rows"], note["files"]) == (5, 1)
