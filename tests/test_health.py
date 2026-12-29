from datetime import UTC, datetime
from pathlib import Path

from warehouse.health import OWN_TESTS, summarize_runs, summarize_tests

TESTS = Path(__file__).parent.parent / "warehouse" / "tests"


def result(unique_id, status="pass"):
    return {"unique_id": unique_id, "status": status}


def test_dbt_results_are_grouped_by_rule():
    results = [
        result("model.grid.fct_demand", "success"),
        result("test.grid.not_null_fct_demand_area.abc"),
        result("test.grid.source_not_null_raw_replies_file_name.def", "fail"),
        result("test.grid.no_missing_hours"),
        result("unit_test.grid.eia_value_history.only_changed_values_are_kept"),
        result("test.grid.a_new_test", "error"),
    ]
    found = {
        group["rule"]: (group["passed"], group["total"])
        for group in summarize_tests({"results": results})
    }
    assert found == {
        "No empty values where there must be one": (1, 2),
        OWN_TESTS["no_missing_hours"]: (1, 1),
        OWN_TESTS["only_changed_values_are_kept"]: (1, 1),
        "A new test": (0, 1),
    }


def test_every_test_file_has_a_plain_description():
    assert {path.stem for path in TESTS.glob("*.sql")} <= OWN_TESTS.keys()


def test_failed_runs_are_listed_newest_first():
    def run(hour, *failed):
        results = [
            {"dataset": name, "status": "failed" if name in failed else "ok"}
            for name in ("alerts", "pjm_zones")
        ]
        status = "failed" if failed else "ok"
        return datetime(2026, 1, 1, hour, tzinfo=UTC), status, results

    found = summarize_runs([run(1, "alerts"), run(2), run(3, "alerts", "pjm_zones")])
    assert found["total"] == 3
    assert found["last_at"] == "2026-01-01T03:00:00+00:00"
    assert [problem["failed"] for problem in found["problems"]] == [
        ["alerts", "pjm_zones"],
        ["alerts"],
    ]
