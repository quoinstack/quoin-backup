from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from quoin_backup import (
    BackupError,
    DatabaseFacts,
    check_pg_dump_major,
    pg_dump_argv,
    pg_dump_env,
    pg_dump_major,
)


def _completed(
    argv: list[str], code: int = 0, stdout: str = "", stderr: str = ""
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(argv, code, stdout, stderr)


def test_pg_dump_major_parses_stdout() -> None:
    seen: dict[str, object] = {}

    def runner(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen.update(kwargs)
        return _completed(argv, stdout="pg_dump (PostgreSQL) 18.1)\n")

    assert pg_dump_major("pg_dump", runner=runner) == 18
    assert seen["stdin"] is subprocess.DEVNULL


def test_pg_dump_major_parses_stderr_fallback() -> None:
    def runner(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return _completed(argv, stdout="", stderr="pg_dump (PostgreSQL) 17.4)")

    assert pg_dump_major("pg_dump", runner=runner) == 17


def test_pg_dump_major_failure_is_redacted() -> None:
    secret = "p@ss"

    def runner(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return _completed(argv, code=2, stderr=f"boom {secret}")

    with pytest.raises(BackupError, match="exit code 2") as info:
        pg_dump_major("pg_dump", secret=secret, runner=runner)
    assert secret not in str(info.value)
    assert "***" in str(info.value)


def test_pg_dump_major_failure_without_detail() -> None:
    def runner(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return _completed(argv, code=2)

    with pytest.raises(BackupError, match="exit code 2$"):
        pg_dump_major("pg_dump", runner=runner)


def test_pg_dump_major_unparseable_output() -> None:
    def runner(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return _completed(argv, stdout="not a version")

    with pytest.raises(BackupError, match="could not parse pg_dump version"):
        pg_dump_major("pg_dump", runner=runner)


def test_pg_dump_major_oserror() -> None:
    def runner(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise OSError("no such binary")

    with pytest.raises(BackupError, match="could not run pg_dump"):
        pg_dump_major("pg_dump", runner=runner)


def test_check_pg_dump_major_accepts_equal_or_newer() -> None:
    def runner(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return _completed(argv, stdout="pg_dump (PostgreSQL) 18.0)")

    assert check_pg_dump_major("pg_dump", 180000, runner=runner) == 18
    assert check_pg_dump_major("pg_dump", 170000, runner=runner) == 18


def test_check_pg_dump_major_rejects_older() -> None:
    def runner(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return _completed(argv, stdout="pg_dump (PostgreSQL) 16.2)")

    with pytest.raises(BackupError, match="cannot dump server major 18") as info:
        check_pg_dump_major("pg_dump", 180000, env_var="HOST_PG", runner=runner)
    assert "HOST_PG" in str(info.value)


def test_pg_dump_argv_includes_connection_flags(tmp_path: Path) -> None:
    facts = DatabaseFacts(
        database="appdb", host="db.example", port=5432, username="app", password="secret"
    )
    argv = pg_dump_argv("pg_dump", tmp_path / "dump.tmp", facts, extra_args=["--no-owner"])
    assert argv == [
        "pg_dump",
        "-Fc",
        "-h",
        "db.example",
        "-p",
        "5432",
        "-U",
        "app",
        "--no-owner",
        "-d",
        "appdb",
        "-f",
        str(tmp_path / "dump.tmp"),
    ]
    assert "secret" not in " ".join(argv)


def test_pg_dump_argv_minimal(tmp_path: Path) -> None:
    argv = pg_dump_argv("pg_dump", tmp_path / "dump.tmp", DatabaseFacts(database="appdb"))
    assert argv == ["pg_dump", "-Fc", "-d", "appdb", "-f", str(tmp_path / "dump.tmp")]


def test_pg_dump_env_sets_password_and_copies() -> None:
    base = {"PATH": "/bin"}
    facts = DatabaseFacts(database="appdb", password="secret")
    env = pg_dump_env(facts, environ=base)
    assert env == {"PATH": "/bin", "PGPASSWORD": "secret"}
    assert base == {"PATH": "/bin"}


def test_pg_dump_env_preserves_operator_password_without_dsn_password() -> None:
    env = pg_dump_env(DatabaseFacts(database="appdb"), environ={"PGPASSWORD": "operator"})
    assert env["PGPASSWORD"] == "operator"


def test_pg_dump_env_defaults_to_process_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PGPASSWORD", "operator")
    env = pg_dump_env(DatabaseFacts(database="appdb"))
    assert env["PGPASSWORD"] == "operator"
