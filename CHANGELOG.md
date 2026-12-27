# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-27

### Added

- `unique_run_stamp` and `normalize_utc`: public helpers for host-created
  extra artifacts, returning a collision-free UTC run stamp across multiple
  artifact names (and the manifest) while sharing the producer's timestamp
  normalization.

## [0.1.0] - 2026-12-20

### Added

- `DatabaseFacts.from_dsn` and `safe_dsn`: PostgreSQL URL facts without a
  third-party driver, with the password excluded from repr and rendered DSNs.
- `redact_secret`: raw and percent-encoded credential scrubbing.
- `resolve_pg_dump` and `resolve_output_dir`: explicit, environment, then
  PATH/default discovery.
- `pg_dump_major`, `check_pg_dump_major`, `pg_dump_argv` and `pg_dump_env`.
- `hash_file`, `BackupStaging` and `ensure_output_dir`: staged writes,
  SHA-256 and size, atomic publish and failed-run cleanup.
- `ManifestEnvelope`, `SeparateCustodyItem`, `build_manifest`,
  `manifest_json` and `utc_timestamp`: the common manifest envelope.
- `create_backup`, `BackupResult` and `ManifestContext`: the generic
  single-database producer with host extras.
- `build_parser` and `run_backup`: the CLI skeleton hosts extend.

### Fixed

- `redact_secret` now matches percent-encoded forms case-insensitively per
  hex digit, so upper-, lower- and partially mixed-case encodings all redact.

### Changed

- `DatabaseFacts.from_dsn` accepts PostgreSQL driver-suffixed schemes
  (`postgresql+psycopg`, `postgres+asyncpg`, ...); non-PostgreSQL schemes
  are rejected clearly.
- pg_dump runs with `stdin=DEVNULL`, so it cannot hang on or consume
  interactive input.
- `__version__` is read from installed distribution metadata; the
  `pyproject.toml` version is the single source of truth.
- Manifest docs state that the producer owns the shared `dump` entry while
  hosts own their additional payload fields.
