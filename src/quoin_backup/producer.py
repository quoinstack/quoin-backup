"""Generic single-database pg_dump producer shared by the host apps."""

from __future__ import annotations

import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from quoin_backup.config import (
    DEFAULT_DUMP_NAME,
    DEFAULT_PG_DUMP_ENV_VAR,
    MANIFEST_ENVELOPE_VERSION,
)
from quoin_backup.discovery import resolve_pg_dump
from quoin_backup.dsn import DatabaseFacts
from quoin_backup.errors import BackupError
from quoin_backup.manifest import (
    ManifestEnvelope,
    SeparateCustodyItem,
    build_manifest,
    manifest_json,
)
from quoin_backup.pg_dump import (
    Runner,
    _run_pg_dump,
    check_pg_dump_major,
    pg_dump_argv,
    pg_dump_env,
)
from quoin_backup.staging import BackupStaging, FileDigest, ensure_output_dir


@dataclass(frozen=True)
class BackupResult:
    """A completed backup: the manifest location and the published dump."""

    manifest_path: Path
    created_at: datetime
    dump: FileDigest
    manifest: Mapping[str, Any]


@dataclass(frozen=True)
class ManifestContext:
    """What a host hook sees when it adds its own manifest payload."""

    created_at: datetime
    stamp: str
    output_dir: Path
    dump: FileDigest
    staging: BackupStaging


def normalize_utc(value: datetime | None = None) -> datetime:
    """Normalize an optional datetime to an aware UTC datetime.

    Naive datetimes are treated as UTC; None means the current UTC time.
    """
    created = value if value is not None else datetime.now(UTC)
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    return created.astimezone(UTC)


def unique_run_stamp(
    output_dir: Path,
    created: datetime,
    artifact_names: str | Sequence[str] = (),
) -> str:
    """Return a UTC run stamp whose artifact and manifest names are free.

    Candidate files are ``<stamp>-<name>`` for every artifact name (a
    single string is treated as one name) plus ``<stamp>-manifest.json``.
    If any exists, ``-1``, ``-2`` ... is appended to the stamp until all
    names are free. ``created`` is normalized to UTC first.
    """
    stamp = normalize_utc(created).strftime("%Y%m%dT%H%M%S-%fZ")
    names = (artifact_names,) if isinstance(artifact_names, str) else tuple(artifact_names)
    run_stamp = stamp
    suffix = 0
    while any((output_dir / f"{run_stamp}-{name}").exists() for name in (*names, "manifest.json")):
        suffix += 1
        run_stamp = f"{stamp}-{suffix}"
    return run_stamp


def create_backup(
    output_dir: Path,
    *,
    facts: DatabaseFacts,
    app_version: str,
    method: str,
    pg_dump_bin: str | None = None,
    pg_dump_env_var: str = DEFAULT_PG_DUMP_ENV_VAR,
    server_version_num: int | None = None,
    dump_name: str = DEFAULT_DUMP_NAME,
    manifest_format_version: int = MANIFEST_ENVELOPE_VERSION,
    separate_custody: Sequence[SeparateCustodyItem] = (),
    manifest_extras: Callable[[ManifestContext], Mapping[str, Any]] | None = None,
    now: datetime | None = None,
    environ: Mapping[str, str] | None = None,
    runner: Runner = subprocess.run,
) -> BackupResult:
    """Dump one database into output_dir with a manifest, atomically.

    Writes <stamp>-<dump_name> and <stamp>-manifest.json (UTC stamp).
    Everything is staged under a temporary name and renamed into place;
    the manifest is renamed last, so a set without a manifest is
    incomplete and must not be restored. On any failure this run's staged
    and already-published files are removed and BackupError is raised.
    Earlier sets are never overwritten.

    A host may pass manifest_extras to stage extra artifacts through the
    supplied staging object and add payload fields to the manifest. The
    shared dump entry cannot be replaced.
    """
    created = normalize_utc(now)
    binary = resolve_pg_dump(pg_dump_bin, env_var=pg_dump_env_var, environ=environ)
    if server_version_num is not None:
        check_pg_dump_major(
            binary,
            server_version_num,
            env_var=pg_dump_env_var,
            secret=facts.password,
            runner=runner,
        )
    output_dir = ensure_output_dir(output_dir)
    run_stamp = unique_run_stamp(output_dir, created, (dump_name,))
    dump_path = output_dir / f"{run_stamp}-{dump_name}"
    manifest_path = output_dir / f"{run_stamp}-manifest.json"
    staging = BackupStaging(output_dir)
    try:
        staged_dump = staging.stage(dump_path.name)
        argv = pg_dump_argv(binary, staged_dump, facts)
        env = pg_dump_env(facts, environ=environ)
        _run_pg_dump(
            binary,
            argv,
            secret=facts.password,
            runner=runner,
            env=env,
        )
        if not staged_dump.is_file():
            raise BackupError("pg_dump exited 0 but produced no dump file")
        if staged_dump.stat().st_size == 0:
            raise BackupError("pg_dump produced an empty dump file")
        dump = staging.publish(staged_dump, dump_path)
        context = ManifestContext(
            created_at=created,
            stamp=run_stamp,
            output_dir=output_dir,
            dump=dump,
            staging=staging,
        )
        extras = dict(manifest_extras(context)) if manifest_extras is not None else {}
        if "dump" in extras:
            raise BackupError("manifest extras may not replace the shared 'dump' entry")
        manifest = build_manifest(
            ManifestEnvelope(
                app_version=app_version,
                method=method,
                format_version=manifest_format_version,
                separate_custody=tuple(separate_custody),
            ),
            created_at=created,
            entries={
                "dump": {
                    "file": dump.path.name,
                    "sha256": dump.sha256,
                    "size_bytes": dump.size_bytes,
                },
                **extras,
            },
        )
        staged_manifest = staging.stage(manifest_path.name)
        try:
            staged_manifest.write_text(manifest_json(manifest), encoding="utf-8")
        except OSError as exc:
            raise BackupError(f"could not write manifest: {exc}") from exc
        staging.publish(staged_manifest, manifest_path)
    except BaseException as exc:
        staging.cleanup()
        if isinstance(exc, BackupError):
            raise
        if isinstance(exc, OSError):
            raise BackupError(f"backup failed: {exc}") from exc
        raise
    return BackupResult(
        manifest_path=manifest_path,
        created_at=created,
        dump=dump,
        manifest=manifest,
    )
