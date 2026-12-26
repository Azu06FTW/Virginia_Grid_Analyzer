# Virginia Grid Intelligence Platform

A data pipeline that collects electricity and weather data for Dominion's part of the grid and the wider PJM grid, checks it, and studies how demand is changing.

**Status:** being set up. See [planning.md](planning.md) for the design and build plan.

This is a portfolio project, not an official or operational tool.

## Local setup

1. Install [uv](https://docs.astral.sh/uv/) and Git.
2. Run `uv sync`, then `uv run pre-commit install`.
3. Copy `.env.example` to `.env` and fill it in. Git ignores `.env`.
