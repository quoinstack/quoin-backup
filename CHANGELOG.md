# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
