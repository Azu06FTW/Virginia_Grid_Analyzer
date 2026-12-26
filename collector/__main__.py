"""Run the collector on a laptop and save files to a local folder."""

import argparse
import os
import sys
from pathlib import Path

from collector.run import build_jobs, collect
from collector.storage import LocalStore


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m collector", description=__doc__)
    parser.add_argument("--days", type=int, default=3, help="how many past days to ask for")
    parser.add_argument("--alert-hours", type=int, default=6, help="how far back to get alerts")
    parser.add_argument("--out", type=Path, default=Path("data"), help="where to save files")
    args = parser.parse_args()
    if args.days < 1 or args.alert_hours < 1:
        parser.error("--days and --alert-hours must be at least 1")
    names = ("EIA_API_KEY", "NWS_CONTACT_EMAIL")
    api_key, contact = (os.environ.get(name, "").strip() for name in names)
    if not api_key or not contact:
        parser.error("EIA_API_KEY and NWS_CONTACT_EMAIL must both be set")

    log = collect(LocalStore(args.out), build_jobs(api_key, contact, args.days, args.alert_hours))
    for r in log["results"]:
        print(f"{r['dataset']}: {r['status']}, {r['rows']} rows, {r['files']} file(s)")
        if r["error"]:
            print(f"  {r['error']}")
    return 0 if log["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
