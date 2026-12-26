"""Start the collector on AWS Lambda."""

import json
import os
from typing import Any

import boto3  # Supplied by Lambda, so it is not in our package

from collector.run import build_jobs, collect
from collector.storage import S3Store

# Hourly runs refill recent days. One daily run looks further back for late data.
MODES = {
    "hourly": {"days": 3, "alert_hours": 6},
    "daily": {"days": 35, "alert_hours": 7 * 24},
}


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    mode = event.get("mode", "hourly")
    window = MODES[mode]
    ssm = boto3.client("ssm")

    def secret(variable: str) -> str:
        reply = ssm.get_parameter(Name=os.environ[variable], WithDecryption=True)
        return reply["Parameter"]["Value"]

    jobs = build_jobs(secret("EIA_KEY_PARAMETER"), secret("CONTACT_PARAMETER"), **window)
    log = collect(S3Store(boto3.client("s3"), os.environ["BUCKET"]), jobs)
    print(json.dumps({"mode": mode, **log}))
    if log["status"] != "ok":
        failed = [r["dataset"] for r in log["results"] if r["status"] != "ok"]
        raise RuntimeError(f"Collection failed for: {', '.join(failed)}")  # Triggers the email
    return {"run_id": log["run_id"], "status": log["status"]}
