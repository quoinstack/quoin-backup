# quoin-backup

Framework-free PostgreSQL backup producer helpers shared by the ecosystem's
Python applications: pg_dump discovery and version checks, DSN facts with
credential scrubbing, argv and PGPASSWORD construction, staged atomic
publication with SHA-256, and the manifest common envelope. It is a plain
standard-library library: no web framework, database driver, scheduler,
encryption or off-host shipping is imported.

## Status

Published to PyPI: `quoin-backup` 0.1.0
(<https://pypi.org/project/quoin-backup/0.1.0/>). Install it with
`pip install quoin-backup` (or `uv add quoin-backup`). Releases are cut from
the `quoin-backup-v<version>` tag and published by Trusted Publishing from
the protected `pypi-quoin-backup` environment (ADR 0020); five host apps
currently pin `quoin-backup==0.1.0`.

## Links

- Source, issues and releases: <https://github.com/quoinstack/quoin-backup>
- Changelog: [CHANGELOG.md](CHANGELOG.md)

## Quick start

```python
from pathlib import Path

from quoin_backup import DatabaseFacts, create_backup

facts = DatabaseFacts.from_dsn("postgresql://app:secret@db.example/appdb")
result = create_backup(
    Path("data/backups"),
    facts=facts,
    app_version="1.2.3",
    method="pg_dump -Fc",
)
print(result.manifest_path)
```

Hosts pass their own server version, environment variable names and manifest
extras. A host hook can stage extra artifacts through
`ManifestContext.staging` and merge extra payload fields; it cannot replace
the shared `dump` entry. Hosts that create their own extra artifact names use
`unique_run_stamp(output_dir, created, artifact_names)` (and `normalize_utc`)
to get the same collision-suffixed UTC stamp as the producer.

## Shared surface

- pg_dump discovery: explicit argument, then a host-named environment
  variable, then PATH.
- pg_dump major parsing and a server-major compatibility check that fails
  before anything is written.
- DSN facts (host, port, user, database, password) without a third-party
  driver; the password is excluded from repr.
- Credential scrubbing for raw and percent-encoded forms.
- pg_dump argv and the PGPASSWORD child environment.
- Staged writes, SHA-256 and size, atomic publish, manifest-last ordering and
  failed-run cleanup.
- Manifest common envelope, JSON rendering and the producer/CLI skeleton.
- Shared UTC normalization and collision-free run stamps for host-created
  extra artifacts (`normalize_utc`, `unique_run_stamp`).

## Host-owned surface

Each host keeps its settings and environment variable names, output-dir
defaults, database facts reads (Alembic version, server version, schema
version), app-specific snapshots (attachments, SQLite outbox, config keys,
secret-manifest notes), manifest payload fields and restore documentation.
Scheduling, retention, encryption, off-host shipping and dead-man alerting
are deployment-profile concerns (ADR 0006), never this package.

## Manifest envelope

The envelope is `format_version`, `app_version`, `created_at`, `method`
and `separate_custody`. The producer owns the shared `dump` entry
(`file`, `sha256`, `size_bytes`); additional host payload keys such as
`attachments` or `databases` are merged unchanged after it, and a host hook
cannot replace `dump`. The package does not freeze host-specific fields and
does not rename existing ones.

## Secrets

The database password never appears in argv, manifests, logs or exception
messages. It is passed only through `PGPASSWORD`; error text is scrubbed of
the raw password and its percent-encoded forms, longest form first.

## Configuration

The package reads no configuration itself. Hosts pass environment variable
names and defaults; the standalone defaults are `QUOIN_PG_DUMP_BIN` and
`QUOIN_BACKUP_DIR`. There is no default secret and no global state.

## Layout

- `src/quoin_backup/` -- the typed import package (`py.typed`).
  - `config.py` -- default environment variable names and constants.
  - `errors.py` -- `BackupError`.
  - `redaction.py` -- `redact_secret`.
  - `dsn.py` -- `DatabaseFacts`.
  - `discovery.py` -- `resolve_pg_dump`, `resolve_output_dir`.
  - `pg_dump.py` -- version checks, argv and child env.
  - `staging.py` -- `hash_file`, `BackupStaging`, `ensure_output_dir`.
  - `manifest.py` -- envelope, `build_manifest`, `manifest_json`.
  - `producer.py` -- `create_backup`, `BackupResult`, `ManifestContext`,
    `normalize_utc`, `unique_run_stamp`.
  - `cli.py` -- `build_parser`, `run_backup`.
- `tests/` -- unit tests with temp directories, mocked subprocesses and
  synthetic dump bytes; no real database or secret is used.
- `.github/workflows/` -- CI and the tag-gated Trusted Publishing workflow.

## Verification

The checks CI runs (see `AGENTS.md` for the authoritative commands):
`uv lock --check`, `uv sync --frozen`, `ruff check`, `ruff format --check`,
`mypy` (strict), `pytest` with branch coverage at or above 95%, and
`uv build` plus a wheel/sdist content inspection.

## License

MIT -- see `LICENSE`.
