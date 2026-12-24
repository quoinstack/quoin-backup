# AGENTS.md

## Purpose

Quoin is the ecosystem's shared, framework-free backup producer helpers
library (distribution `quoin-backup`, import package `quoin_backup`). Five
host apps currently pin `quoin-backup==0.1.0` (the published PyPI release) as
an exact-pinned dependency; this repo stays standalone and never imports a
host.

## Repository layout

- `src/quoin_backup/` -- the typed import package (`py.typed`):
  `config`, `errors`, `redaction`, `dsn`, `discovery`, `pg_dump`,
  `staging`, `manifest`, `producer`, `cli`.
- `tests/` -- pytest suite using temp directories, mocked subprocesses and
  synthetic dump bytes; never a real database, DSN or secret.
- `pyproject.toml` -- project metadata, uv build backend, ruff/mypy/pytest
  and coverage configuration. `uv.lock` is committed and generated.
- `.github/workflows/ci.yml` -- reusable CI (also called by the publish gate).
- `.github/workflows/publish.yml` -- tag-gated Trusted Publishing to PyPI.

## Commands

- Lock (offline when needed): `uv lock` / `uv lock --offline`
- Install locked: `uv sync --frozen`
- Tests with branch coverage (floor 95%): `uv run pytest`
- Lint: `uv run ruff check .`
- Format check: `uv run ruff format --check .` (write: `uv run ruff format .`)
- Type check (strict): `uv run mypy`
- Build: `uv build` (inspect `dist/` for forbidden files)
- Everything before a commit: `uv lock --check`, `uv sync --frozen`,
  `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy`,
  `uv run pytest`, `uv build`

## Conventions

- `requires-python >= 3.14`; zero runtime dependencies -- standard library
  only (`argparse`, `dataclasses`, `datetime`, `hashlib`, `json`, `os`,
  `pathlib`, `re`, `shutil`, `subprocess`, `urllib.parse`). Never import
  FastAPI, Starlette, SQLAlchemy, Pydantic, psycopg or any host.
- The database password must never appear in argv, a manifest, a log line,
  an exception message or a repr. It goes only into `PGPASSWORD`; scrub raw
  and percent-encoded forms, longest first.
- Only the manifest common envelope and the producer's shared `dump`
  entry are owned here. Host payload fields are merged unchanged, never
  renamed or frozen.
- Keep producer behavior generic: no scheduler, retention, encryption,
  off-host shipping, dead-man alerting, estate hostname or backup-tool
  specific (ADR 0006).
- Tests are behavioral and meaningful: every new branch gets a test, not just
  a coverage hit. Use temp directories and mocked subprocesses; never a real
  secret.
- `uv.lock` is generated: change dependency ranges in `pyproject.toml`, then
  re-lock; never hand-edit it. `.env` files and secrets are never committed.
- Cross-app behavior follows the ecosystem hub's `docs/principles.md`
  (ADR 0011): standalone first, integrate only at the edge over a public
  contract, and record the edge in the hub's `repos.yaml`.
- Distribution follows ADR 0012: public PyPI via Trusted Publishing only,
  tag `quoin-backup-v<version>` gated on `pyproject.toml`, protected
  `pypi-quoin-backup` environment, no long-lived tokens.
