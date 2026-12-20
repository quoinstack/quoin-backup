"""Where the producer finds pg_dump and its output directory."""

from __future__ import annotations

import os
import shutil
from collections.abc import Mapping
from pathlib import Path

from quoin_backup.config import DEFAULT_BACKUP_DIR_ENV_VAR, DEFAULT_PG_DUMP_ENV_VAR
from quoin_backup.errors import BackupError


def resolve_pg_dump(
    explicit: str | None,
    *,
    env_var: str = DEFAULT_PG_DUMP_ENV_VAR,
    environ: Mapping[str, str] | None = None,
) -> str:
    """Locate pg_dump: explicit argument, then env_var, then PATH."""
    env = os.environ if environ is None else environ
    candidate = explicit or env.get(env_var) or "pg_dump"
    resolved = shutil.which(candidate)
    if resolved is None:
        raise BackupError(
            f"pg_dump binary not found: {candidate!r}. Install a postgresql-client "
            f"matching or newer than the server, or set {env_var} "
            "(or --pg-dump-bin) to a pg_dump binary."
        )
    return resolved


def resolve_output_dir(
    explicit: Path | None,
    *,
    env_var: str = DEFAULT_BACKUP_DIR_ENV_VAR,
    default: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> Path:
    """Where backup sets are written: argument, then env_var, then default.

    The default is <cwd>/data/backups when the host supplies none. No path
    is baked into the package.
    """
    if explicit is not None:
        return explicit
    env = os.environ if environ is None else environ
    configured = env.get(env_var)
    if configured:
        return Path(configured)
    return default if default is not None else Path.cwd() / "data" / "backups"
