"""Build dist/collector.zip for AWS Lambda.

Run with: uv run python infrastructure/package_lambda.py
"""

import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = DIST / "collector"


def main() -> None:
    shutil.rmtree(BUILD, ignore_errors=True)
    BUILD.mkdir(parents=True)
    needs = DIST / "collector-requirements.txt"
    export = "uv export --quiet --locked --only-group collector --output-file".split()
    subprocess.run([*export, str(needs)], cwd=ROOT, check=True)
    # Fetch Linux packages, whatever computer this runs on
    install = "uv pip install --quiet --require-hashes --only-binary :all: --python-version 3.12"
    target = ["--python-platform", "x86_64-manylinux2014", "--target", str(BUILD)]
    subprocess.run([*install.split(), *target, "-r", str(needs)], cwd=ROOT, check=True)
    ignore = shutil.ignore_patterns("__pycache__")
    shutil.copytree(ROOT / "collector", BUILD / "collector", ignore=ignore)

    archive = DIST / "collector.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as file:
        for path in sorted(BUILD.rglob("*")):
            if path.is_file():
                file.write(path, path.relative_to(BUILD).as_posix())
    print(f"{archive.relative_to(ROOT).as_posix()}: {archive.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
