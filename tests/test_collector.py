import gzip
import json
from datetime import UTC, datetime

import pytest
import requests

from collector import eia
from collector.eia import DATASETS, CollectError, Dataset, fetch_pages
from collector.run import collect
from collector.storage import LocalStore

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
    session = FakeSession(*[reply(status=500, text="")] * eia.MAX_ATTEMPTS)
    with pytest.raises(CollectError, match="HTTP 500"):
        fetch(session)
    assert len(session.calls) == eia.MAX_ATTEMPTS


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
    log = collect(
        LocalStore(tmp_path), KEY, datasets=[DEMAND], session=FakeSession(reply(text=text))
    )
    (path,) = (tmp_path / "raw/eia/demand").rglob("*.json.gz")
    record = read(path)
    assert record["reply"] == text.replace(KEY, "[REMOVED]")
    assert record["run_id"] == log["run_id"]
    assert record["fetched_at"] and record["request"]["url"].endswith("/region-data/data/")
    assert all(KEY.encode() not in gzip.decompress(p.read_bytes()) for p in tmp_path.rglob("*.gz"))


def test_one_failure_does_not_stop_the_others_but_fails_the_run(tmp_path):
    other = Dataset("other", "fuel-type-data", (), ("type",))
    session = FakeSession(reply(status=403, text=""), reply(rows(1), 1))
    log = collect(LocalStore(tmp_path), KEY, datasets=[DEMAND, other], session=session)
    assert log["status"] == "failed"
    assert [r["status"] for r in log["results"]] == ["failed", "ok"]
    (path,) = (tmp_path / "runs").rglob("*.json.gz")
    assert read(path) == log


def test_unexpected_errors_do_not_leak_details(tmp_path):
    session = FakeSession(RuntimeError(f"broke with {KEY}"))
    log = collect(LocalStore(tmp_path), KEY, datasets=[DEMAND], session=session)
    assert log["results"][0]["error"] == "Unexpected RuntimeError"


def test_saved_files_cannot_be_overwritten(tmp_path):
    store = LocalStore(tmp_path)
    store.save("a/file.gz", b"first")
    with pytest.raises(FileExistsError):
        store.save("a/file.gz", b"second")
    assert (tmp_path / "a/file.gz").read_bytes() == b"first"


def test_dataset_names_are_unique():
    assert len({d.name for d in DATASETS}) == len(DATASETS)
