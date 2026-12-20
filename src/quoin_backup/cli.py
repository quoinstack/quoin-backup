"""Argparse CLI skeleton hosts extend with their own arguments and handler."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from quoin_backup.config import DEFAULT_BACKUP_DIR_ENV_VAR, DEFAULT_PG_DUMP_ENV_VAR
from quoin_backup.errors import BackupError
from quoin_backup.producer import BackupResult


def build_parser(
    *,
    prog: str,
    description: str,
    pg_dump_env_var: str = DEFAULT_PG_DUMP_ENV_VAR,
    backup_dir_env_var: str = DEFAULT_BACKUP_DIR_ENV_VAR,
) -> argparse.ArgumentParser:
    """A parser with the producer arguments every host shares."""
    parser = argparse.ArgumentParser(prog=prog, description=description)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help=f"backup output directory (default: {backup_dir_env_var}, else <cwd>/data/backups)",
    )
    parser.add_argument(
        "--pg-dump-bin",
        default=None,
        help=(
            f"pg_dump binary to run (default: {pg_dump_env_var}, else pg_dump on "
            "PATH; major must be >= the server major)"
        ),
    )
    return parser


def run_backup(
    argv: Sequence[str] | None,
    *,
    parser: argparse.ArgumentParser,
    handler: Callable[[argparse.Namespace], BackupResult],
) -> int:
    """Parse args, run the host handler and print the summary; 0 or 1."""
    args = parser.parse_args(argv)
    try:
        result = handler(args)
    except BackupError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: backup failed: {exc}", file=sys.stderr)
        return 1
    print(f"Backup complete: {result.manifest_path}")
    print(
        f"  {result.dump.path.name} ({result.dump.size_bytes} bytes, sha256 {result.dump.sha256})"
    )
    return 0
