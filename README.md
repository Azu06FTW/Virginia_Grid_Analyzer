# Virginia Grid Intelligence Platform

A data pipeline that collects electricity and weather data for Dominion's part of the grid and the wider PJM grid, checks it, and studies how demand is changing.

**Status:** being set up. See [planning.md](planning.md) for the design and build plan.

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

Run the tests with `uv run pytest`. They use made-up replies, so they need no key.
