import gzip
import importlib
import json
import sys
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
import requests

from collector import web
from collector.alerts import fetch_alerts
from collector.eia import DATASETS, Dataset, fetch_pages
from collector.run import Job, build_jobs, collect
from collector.storage import LocalStore, S3Store
from collector.weather import CITIES, FORECAST_DAYS, fetch_weather
from collector.web import CollectError

KEY = "not-a-real-key"
START = datetime(2026, 1, 1, tzinfo=UTC)
DEMAND = Dataset("demand", "region-data", (("respondent", "PJM"),), ("type",))


def rows(count, first=0):
    return [{"period": f"hour-{i}", "type": "D", "value": "1"} for i in range(first, first + count)]


def reply(data=None, total=None, status=200, text=None):
    response = requests.Response()
    response.status_code = status
    if text is None:
        text = json.dumps({"response": {"total": str(total), "data": data}})
    response._content = text.encode()
    response.encoding = "utf-8"
    return response


class FakeSession:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        item = self.replies.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def fetch(session, sleeps=None):
    sleep = sleeps.append if sleeps is not None else lambda _: None
    return list(fetch_pages(session, DEMAND, KEY, START, sleep=sleep))


def eia_job(session, dataset=DEMAND):
    return Job("eia", dataset.name, lambda: fetch_pages(session, dataset, KEY, START))


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def test_follows_pages_until_total_is_reached():
    session = FakeSession(reply(rows(2), 3), reply(rows(1, first=2), 3))
    assert [p.rows for p in fetch(session)] == [2, 1]
    assert [dict(c[1]["params"])["offset"] for c in session.calls] == ["0", "2"]


def test_fails_when_rows_are_missing():
    with pytest.raises(CollectError, match="reported 3 rows, but 2 arrived"):
        fetch(FakeSession(reply(rows(2), 3), reply([], 3)))


def test_fails_when_pages_repeat_a_row():
    with pytest.raises(CollectError, match="1 were unique"):
        fetch(FakeSession(reply(rows(1), 2), reply(rows(1), 2)))


def test_fails_when_there_are_no_rows():
    with pytest.raises(CollectError, match="no rows"):
        fetch(FakeSession(reply([], 0)))


def test_fails_on_an_unexpected_reply():
    with pytest.raises(CollectError, match="unexpected form"):
        fetch(FakeSession(reply(text="<html>")))


def test_retries_temporary_errors_with_growing_waits():
    sleeps = []
    session = FakeSession(reply(status=503, text=""), requests.Timeout(), reply(rows(1), 1))
    assert len(fetch(session, sleeps)) == 1
    assert sleeps == [2, 4]


def test_gives_up_after_the_last_attempt():
    session = FakeSession(*[reply(status=500, text="")] * web.MAX_ATTEMPTS)
    with pytest.raises(CollectError, match="HTTP 500"):
        fetch(session)
    assert len(session.calls) == web.MAX_ATTEMPTS


def test_does_not_retry_a_refused_key():
    session = FakeSession(reply(status=403, text=""))
    with pytest.raises(CollectError, match="HTTP 403"):
        fetch(session)
    assert len(session.calls) == 1


def test_key_is_sent_in_the_header_only():
    session = FakeSession(reply(rows(1), 1))
    fetch(session)
    url, kwargs = session.calls[0]
    assert kwargs["headers"] == {"X-Api-Key": KEY}
    assert KEY not in url + str(kwargs["params"])


def test_saved_file_keeps_the_reply_but_not_the_key(tmp_path):
    text = json.dumps({"response": {"total": "1", "data": rows(1)}, "echo": KEY})
    log = collect(LocalStore(tmp_path), [eia_job(FakeSession(reply(text=text)))])
    (path,) = (tmp_path / "raw/eia/demand").rglob("*.json.gz")
    record = read(path)
    assert record["reply"] == text.replace(KEY, "[REMOVED]")
    assert record["run_id"] == log["run_id"]
    assert record["fetched_at"] and record["request"]["url"].endswith("/region-data/data/")
    assert all(KEY.encode() not in gzip.decompress(p.read_bytes()) for p in tmp_path.rglob("*.gz"))


def test_one_failure_does_not_stop_the_others_but_fails_the_run(tmp_path):
    other = Dataset("other", "fuel-type-data", (), ("type",))
    session = FakeSession(reply(status=403, text=""), reply(rows(1), 1))
    log = collect(LocalStore(tmp_path), [eia_job(session), eia_job(session, other)])
    assert log["status"] == "failed"
    assert [r["status"] for r in log["results"]] == ["failed", "ok"]
    (path,) = (tmp_path / "runs").rglob("*.json.gz")
    assert read(path) == log


def test_unexpected_errors_do_not_leak_details(tmp_path):
    session = FakeSession(RuntimeError(f"broke with {KEY}"))
    log = collect(LocalStore(tmp_path), [eia_job(session)])
    assert log["results"][0]["error"] == "Unexpected RuntimeError"


def test_saved_files_cannot_be_overwritten(tmp_path):
    store = LocalStore(tmp_path)
    store.save("a/file.gz", b"first")
    with pytest.raises(FileExistsError):
        store.save("a/file.gz", b"second")
    assert (tmp_path / "a/file.gz").read_bytes() == b"first"


def test_dataset_names_are_unique():
    assert len({d.name for d in DATASETS}) == len(DATASETS)


ONE_DAY_BACK = (1 + FORECAST_DAYS) * 24
CITY_COUNT = len(CITIES)


def weather_reply(cities=CITY_COUNT, hours=ONE_DAY_BACK, value=50.0):
    city = {"hourly": {"time": list(range(hours)), "temperature_2m": [value] * hours}}
    return reply(text=json.dumps([city] * cities))


def test_weather_covers_every_city():
    session = FakeSession(weather_reply())
    (page,) = fetch_weather(session, "temperature", days=1)
    assert page.rows == len(CITIES) * (1 + FORECAST_DAYS) * 24
    params = dict(session.calls[0][1]["params"])
    assert len(params["latitude"].split(",")) == len(CITIES)
    assert params["timezone"] == "GMT"


@pytest.mark.parametrize(
    ("bad", "message"),
    [
        (weather_reply(cities=2), "missing"),
        (weather_reply(hours=5), "missing"),
        (weather_reply(value=None), "no temperatures"),
        (reply(text='{"error": true}'), "unexpected form"),
    ],
)
def test_weather_fails_when_incomplete(bad, message):
    with pytest.raises(CollectError, match=message):
        list(fetch_weather(FakeSession(bad), "temperature", days=1))


EMAIL = "someone@example.com"
NEXT = "https://api.weather.gov/alerts?cursor=abc"


def alert_reply(count, next_url=None):
    body = {"features": [{"id": i} for i in range(count)], "note": EMAIL}
    if next_url:
        body["pagination"] = {"next": next_url}
    return reply(text=json.dumps(body))


def test_alerts_follow_pages_and_hide_the_contact_address():
    session = FakeSession(alert_reply(2, NEXT), alert_reply(1))
    pages = list(fetch_alerts(session, EMAIL, START))
    assert [p.rows for p in pages] == [2, 1]
    assert session.calls[1][0] == NEXT
    assert EMAIL in session.calls[0][1]["headers"]["User-Agent"]
    assert all(EMAIL not in p.text + p.url + str(p.params) for p in pages)


def test_no_alerts_is_not_a_failure():
    assert [p.rows for p in fetch_alerts(FakeSession(alert_reply(0)), EMAIL, START)] == [0]


def test_alerts_stop_when_the_next_page_links_go_in_a_circle():
    # Seen on 2026-12-27: two alerts with the same time linked to each other forever
    other = "https://api.weather.gov/alerts?cursor=def"
    session = FakeSession(
        alert_reply(41, NEXT), alert_reply(1, other), alert_reply(1, NEXT), alert_reply(1, other)
    )
    assert [p.rows for p in fetch_alerts(session, EMAIL, START)] == [41, 1, 1]


def test_alerts_do_not_follow_links_to_other_sites():
    session = FakeSession(alert_reply(1, "https://elsewhere.example.com/alerts?x=1"))
    with pytest.raises(CollectError, match="unexpected address"):
        list(fetch_alerts(session, EMAIL, START))
    assert len(session.calls) == 1


def test_a_run_covers_all_three_sources():
    jobs = build_jobs(KEY, EMAIL, days=3, alert_hours=6)
    assert {j.source for j in jobs} == {"eia", "open_meteo", "nws"}
    assert len({(j.source, j.dataset) for j in jobs}) == len(jobs)


def test_s3_files_cannot_be_overwritten():
    class Client:
        def put_object(self, **kwargs):
            self.kwargs = kwargs

    client = Client()
    S3Store(client, "bucket").save("a/file.gz", b"x")
    assert client.kwargs == {
        "Bucket": "bucket",
        "Key": "a/file.gz",
        "Body": b"x",
        "IfNoneMatch": "*",
    }


@pytest.mark.parametrize(("event", "days"), [({}, 3), ({"mode": "daily"}, 35)])
def test_lambda_reads_keys_and_raises_when_a_dataset_fails(monkeypatch, event, days):
    ssm = SimpleNamespace(get_parameter=lambda Name, **_: {"Parameter": {"Value": f"{Name}-value"}})
    fake_boto3 = SimpleNamespace(client=lambda name: ssm if name == "ssm" else None)
    monkeypatch.setitem(sys.modules, "boto3", fake_boto3)
    names = {"EIA_KEY_PARAMETER": "eia", "CONTACT_PARAMETER": "contact", "BUCKET": "bucket"}
    for name, value in names.items():
        monkeypatch.setenv(name, value)
    handler = importlib.import_module("collector.handler")
    monkeypatch.setattr(handler, "boto3", fake_boto3)

    asked = {}
    status = "ok"

    def fake_build_jobs(api_key, contact, **window):
        asked.update(api_key=api_key, contact=contact, **window)
        return []

    def fake_collect(store, jobs):
        results = [{"dataset": "alerts", "status": status}]
        return {"run_id": "1", "status": status, "results": results}

    monkeypatch.setattr(handler, "build_jobs", fake_build_jobs)
    monkeypatch.setattr(handler, "collect", fake_collect)
    assert handler.handler(event, None)["status"] == "ok"
    assert (asked["api_key"], asked["contact"], asked["days"]) == (
        "eia-value",
        "contact-value",
        days,
    )
    status = "failed"
    with pytest.raises(RuntimeError, match="alerts"):
        handler.handler(event, None)
