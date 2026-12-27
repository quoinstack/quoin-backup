"""Quoin: framework-free PostgreSQL backup producer helpers."""

from __future__ import annotations

from importlib.metadata import version

from quoin_backup.cli import build_parser, run_backup
from quoin_backup.config import (
    DEFAULT_BACKUP_DIR_ENV_VAR,
    DEFAULT_DUMP_NAME,
    DEFAULT_PG_DUMP_ENV_VAR,
    MANIFEST_ENVELOPE_VERSION,
)
from quoin_backup.discovery import resolve_output_dir, resolve_pg_dump
from quoin_backup.dsn import DatabaseFacts
from quoin_backup.errors import BackupError
from quoin_backup.manifest import (
    ENVELOPE_FIELDS,
    ManifestEnvelope,
    SeparateCustodyItem,
    build_manifest,
    manifest_json,
    utc_timestamp,
)
from quoin_backup.pg_dump import (
    check_pg_dump_major,
    pg_dump_argv,
    pg_dump_env,
    pg_dump_major,
)
from quoin_backup.producer import (
    BackupResult,
    ManifestContext,
    create_backup,
    normalize_utc,
    unique_run_stamp,
)
from quoin_backup.redaction import redact_secret
from quoin_backup.staging import BackupStaging, FileDigest, ensure_output_dir, hash_file

__version__ = version("quoin-backup")

__all__ = [
    "DEFAULT_BACKUP_DIR_ENV_VAR",
    "DEFAULT_DUMP_NAME",
    "DEFAULT_PG_DUMP_ENV_VAR",
    "ENVELOPE_FIELDS",
    "MANIFEST_ENVELOPE_VERSION",
    "BackupError",
    "BackupResult",
    "BackupStaging",
    "DatabaseFacts",
    "FileDigest",
    "ManifestContext",
    "ManifestEnvelope",
    "SeparateCustodyItem",
    "__version__",
    "build_manifest",
    "build_parser",
    "check_pg_dump_major",
    "create_backup",
    "ensure_output_dir",
    "hash_file",
    "manifest_json",
    "normalize_utc",
    "pg_dump_argv",
    "pg_dump_env",
    "pg_dump_major",
    "redact_secret",
    "resolve_output_dir",
    "resolve_pg_dump",
    "run_backup",
    "unique_run_stamp",
    "utc_timestamp",
]
