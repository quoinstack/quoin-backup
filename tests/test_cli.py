from __future__ import annotations

import argparse
from datetime import UTC, datetime
from pathlib import Path

import pytest

from quoin_backup import (
    BackupError,
    BackupResult,
    FileDigest,
    build_parser,
    run_backup,
)


def _result(tmp_path: Path) -> BackupResult:
    return BackupResult(
        manifest_path=tmp_path / "manifest.json",
        created_at=datetime(2026, 12, 20, tzinfo=UTC),
        dump=FileDigest(path=tmp_path / "dump.bin", sha256="abc123", size_bytes=3),
        manifest={},
    )


def test_build_parser_adds_common_arguments() -> None:
    parser = build_parser(
        prog="host-backup",
        description="host backup",
        pg_dump_env_var="HOST_PG_DUMP",
        backup_dir_env_var="HOST_BACKUP_DIR",
    )
    args = parser.parse_args([])
    assert args.output_dir is None
    assert args.pg_dump_bin is None
    help_text = parser.format_help()
    assert "HOST_PG_DUMP" in help_text
    assert "HOST_BACKUP_DIR" in help_text


def test_run_backup_success(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    parser = build_parser(prog="host-backup", description="host backup")
    seen: list[argparse.Namespace] = []

    def handler(args: argparse.Namespace) -> BackupResult:
        seen.append(args)
        return _result(tmp_path)

    code = run_backup(
        ["--output-dir", str(tmp_path), "--pg-dump-bin", "pg_dump"],
        parser=parser,
        handler=handler,
    )
    assert code == 0
    assert seen[0].output_dir == tmp_path
    captured = capsys.readouterr()
    assert "Backup complete" in captured.out
    assert "dump.bin" in captured.out
    assert captured.err == ""


def test_run_backup_reports_backup_error(capsys: pytest.CaptureFixture[str]) -> None:
    parser = build_parser(prog="host-backup", description="host backup")

    def handler(args: argparse.Namespace) -> BackupResult:
        raise BackupError("dump failed")

    assert run_backup([], parser=parser, handler=handler) == 1
    assert "error: dump failed" in capsys.readouterr().err


def test_run_backup_reports_oserror(capsys: pytest.CaptureFixture[str]) -> None:
    parser = build_parser(prog="host-backup", description="host backup")

    def handler(args: argparse.Namespace) -> BackupResult:
        raise OSError("disk full")

    assert run_backup([], parser=parser, handler=handler) == 1
    assert "error: backup failed: disk full" in capsys.readouterr().err
