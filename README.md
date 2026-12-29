# Virginia Grid Intelligence Platform

A data pipeline that collects electricity and weather data for Dominion's part of the grid and the wider PJM grid, checks it, and studies how demand is changing.

**Website:** https://azu06ftw.github.io/Virginia_Grid_Analyzer/

**Status:** first version online; more data and pages are being added. See [planning.md](planning.md) for the design and build plan.

This is a portfolio project, not an official or operational tool.

## Local setup

1. Install [uv](https://docs.astral.sh/uv/) and Git.
2. Run `uv sync`, then `uv run pre-commit install`.
3. Copy `.env.example` to `.env` and fill it in. Git ignores `.env`.

## Collect data

This saves recent electricity data (EIA), temperatures (Open-Meteo) and weather alerts (National Weather Service) to the `data` folder, which git ignores:

```shell
uv run --env-file .env python -m collector
```

To load past months, starting in 2019, into an S3 bucket. It continues where it stopped if it is run again:

```shell
uv run --with boto3 --env-file .env python -m collector.history --bucket NAME --last 2026-11-01
```

Run the tests with `uv run pytest`. They use made-up replies, so they need no key.

## Build the tables

[dbt](https://docs.getdbt.com/) turns the raw files in Snowflake into clean, tested tables. This needs the Snowflake settings in `.env`, and the files loaded with `warehouse/load_raw.sql`:

```shell
uv sync --group warehouse
uv run --group warehouse --env-file .env dbt build --project-dir warehouse --profiles-dir warehouse
```

This builds a development copy. Add `--target prod` to build the production tables.

`warehouse/daily.py` does both parts of the daily job: it loads new files, then runs dbt. The `Dockerfile` packs it so that it runs the same way anywhere:

```shell
docker build -t virginia-grid-daily .
```

The Snowflake settings and key are given when it runs. They are never stored in the image.

To compare the tables with EIA's download files, Dominion's own peaks and airport weather stations, and work out some totals a second way (a few minutes):

```shell
uv run --group warehouse --env-file .env python warehouse/check_sources.py
```

## Run the website

This saves the result file from Snowflake, then opens the site on this computer. It needs [Node.js](https://nodejs.org/) 24:

```shell
uv run --group warehouse --env-file .env python warehouse/export_results.py
cd website
npm ci
npm run dev
```
