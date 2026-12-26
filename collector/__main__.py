"""Run the collector on a laptop and save files to a local folder."""

import argparse
import os
import sys
from pathlib import Path

from collector.run import collect
from collector.storage import LocalStore


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m collector", description=__doc__)
    parser.add_argument("--days", type=int, default=3, help="how many past days to ask for")
    parser.add_argument("--out", type=Path, default=Path("data"), help="where to save files")
    args = parser.parse_args()
    if args.days < 1:
        parser.error("--days must be at least 1")
    api_key = os.environ.get("EIA_API_KEY", "").strip()
    if not api_key:
        parser.error("EIA_API_KEY is not set")

    log = collect(LocalStore(args.out), api_key, days=args.days)
    for r in log["results"]:
        print(f"{r['dataset']}: {r['status']}, {r['rows']} rows, {r['files']} file(s)")
        if r["error"]:
            print(f"  {r['error']}")
    return 0 if log["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
