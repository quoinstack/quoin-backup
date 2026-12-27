from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import pytest

from quoin_backup import (
    ENVELOPE_FIELDS,
    BackupError,
    DatabaseFacts,
    ManifestContext,
    create_backup,
    normalize_utc,
    unique_run_stamp,
)

NOW = datetime(2026, 12, 20, 12, 0, 0, 123456, tzinfo=UTC)
PAYLOAD = b"PGDMP" + bytes(range(64)) * 8
FACTS = DatabaseFacts(
    database="appdb", host="db.example", port=5432, username="app", password="p@ss w0rd"
)


@pytest.fixture(autouse=True)
def _pg_dump_on_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("quoin_backup.discovery.shutil.which", lambda candidate: candidate)


def _completed(
    argv: list[str], code: int = 0, stdout: str = "", stderr: str = ""
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(argv, code, stdout, stderr)


def _dump_runner(
    payload: bytes | None = PAYLOAD, version: str = "pg_dump (PostgreSQL) 18.1)\n"
) -> tuple[object, list[tuple[list[str], dict[str, object]]]]:
    calls: list[tuple[list[str], dict[str, object]]] = []

    def runner(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append((list(argv), kwargs))
        if list(argv)[1:] == ["--version"]:
            return _completed(argv, stdout=version)
        target = Path(argv[argv.index("-f") + 1])
        if payload is not None:
            target.write_bytes(payload)
        return _completed(argv)

    return runner, calls


def _create(tmp_path: Path, runner: object, **overrides: object):
    kwargs: dict[str, object] = {
        "facts": FACTS,
        "app_version": "1.2.3",
        "method": "pg_dump -Fc",
        "now": NOW,
        "runner": runner,
        "environ": {},
    }
    kwargs.update(overrides)
    return create_backup(tmp_path, **kwargs)


def test_create_backup_happy_path(tmp_path: Path) -> None:
    runner, calls = _dump_runner()
    result = _create(tmp_path, runner)
    assert result.created_at == NOW
    assert result.dump.path.name == "20261220T120000-123456Z-database.dump"
    assert result.dump.sha256 == hashlib.sha256(PAYLOAD).hexdigest()
    assert result.dump.size_bytes == len(PAYLOAD)
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert list(manifest)[: len(ENVELOPE_FIELDS)] == list(ENVELOPE_FIELDS)
    assert manifest["dump"] == {
        "file": result.dump.path.name,
        "sha256": result.dump.sha256,
        "size_bytes": result.dump.size_bytes,
    }
    argv, kwargs = calls[0]
    assert FACTS.password not in " ".join(argv)
    assert quote(FACTS.password, safe="") not in " ".join(argv)
    assert kwargs["env"] == {"PGPASSWORD": FACTS.password}
    assert kwargs["stdin"] is subprocess.DEVNULL
    assert FACTS.password not in result.manifest_path.read_text(encoding="utf-8")


def test_create_backup_checks_server_major_first(tmp_path: Path) -> None:
    runner, calls = _dump_runner()
    _create(tmp_path, runner, server_version_num=180000)
    assert calls[0][0][1:] == ["--version"]
    assert calls[1][0][1] == "-Fc"


def test_create_backup_rejects_old_pg_dump_before_dumping(tmp_path: Path) -> None:
    runner, calls = _dump_runner(version="pg_dump (PostgreSQL) 16.2)\n")
    with pytest.raises(BackupError, match="cannot dump server major 18"):
        _create(tmp_path, runner, server_version_num=180000)
    assert len(calls) == 1
    assert list(tmp_path.iterdir()) == []


def test_create_backup_scrubs_password_from_pg_dump_error(tmp_path: Path) -> None:
    encoded = quote(FACTS.password, safe="")

    def runner(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return _completed(
            argv, code=1, stderr=f"connection failed for {FACTS.password} at :{encoded}@host"
        )

    with pytest.raises(BackupError) as info:
        _create(tmp_path, runner)
    message = str(info.value)
    assert FACTS.password not in message
    assert encoded not in message
    assert "***" in message
    assert list(tmp_path.iterdir()) == []


def test_create_backup_wraps_runner_oserror(tmp_path: Path) -> None:
    def runner(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise OSError("no exec")

    with pytest.raises(BackupError, match="could not run pg_dump"):
        _create(tmp_path, runner)


def test_create_backup_requires_dump_file(tmp_path: Path) -> None:
    runner, _ = _dump_runner(payload=None)
    with pytest.raises(BackupError, match="produced no dump file"):
        _create(tmp_path, runner)


def test_create_backup_rejects_empty_dump(tmp_path: Path) -> None:
    runner, _ = _dump_runner(payload=b"")
    with pytest.raises(BackupError, match="empty dump file"):
        _create(tmp_path, runner)


def test_create_backup_publishes_host_extras(tmp_path: Path) -> None:
    runner, _ = _dump_runner()

    def extras(context: ManifestContext) -> dict[str, object]:
        staged = context.staging.stage("host.bin")
        staged.write_bytes(b"host data")
        digest = context.staging.publish(staged, context.output_dir / "host.bin")
        return {
            "attachments": {
                "file": digest.path.name,
                "sha256": digest.sha256,
                "size_bytes": digest.size_bytes,
            }
        }

    result = _create(tmp_path, runner, manifest_extras=extras)
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["attachments"]["sha256"] == hashlib.sha256(b"host data").hexdigest()
    assert (tmp_path / "host.bin").exists()


def test_create_backup_rejects_host_override_of_dump(tmp_path: Path) -> None:
    runner, _ = _dump_runner()
    with pytest.raises(BackupError, match="shared 'dump'"):
        _create(tmp_path, runner, manifest_extras=lambda context: {"dump": {}})
    assert list(tmp_path.iterdir()) == []


def test_create_backup_cleans_up_when_host_hook_fails(tmp_path: Path) -> None:
    runner, _ = _dump_runner()

    def extras(context: ManifestContext) -> dict[str, object]:
        staged = context.staging.stage("host.bin")
        staged.write_bytes(b"host data")
        context.staging.publish(staged, context.output_dir / "host.bin")
        raise BackupError("host failed")

    with pytest.raises(BackupError, match="host failed"):
        _create(tmp_path, runner, manifest_extras=extras)
    assert list(tmp_path.iterdir()) == []


def test_create_backup_reraises_unexpected_hook_error_after_cleanup(tmp_path: Path) -> None:
    runner, _ = _dump_runner()

    def extras(context: ManifestContext) -> dict[str, object]:
        raise RuntimeError("bug")

    with pytest.raises(RuntimeError, match="bug"):
        _create(tmp_path, runner, manifest_extras=extras)
    assert list(tmp_path.iterdir()) == []


def test_create_backup_manifest_write_error_is_wrapped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner, _ = _dump_runner()

    def fail(self: Path, *args: object, **kwargs: object) -> int:
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_text", fail)
    with pytest.raises(BackupError, match="could not write manifest"):
        _create(tmp_path, runner)
    assert list(tmp_path.iterdir()) == []


def test_create_backup_avoids_manifest_stamp_collision(tmp_path: Path) -> None:
    (tmp_path / "20261220T120000-123456Z-manifest.json").write_text("{}", encoding="utf-8")
    runner, _ = _dump_runner()
    result = _create(tmp_path, runner)
    assert result.manifest_path.name == "20261220T120000-123456Z-1-manifest.json"


def test_create_backup_avoids_dump_stamp_collision(tmp_path: Path) -> None:
    (tmp_path / "20261220T120000-123456Z-database.dump").write_bytes(b"old")
    runner, _ = _dump_runner()
    result = _create(tmp_path, runner)
    assert result.dump.path.name == "20261220T120000-123456Z-1-database.dump"


def test_unique_run_stamp_formats_and_normalizes_created(tmp_path: Path) -> None:
    offset = datetime(2026, 12, 20, 14, 0, 0, 123456, tzinfo=timezone(timedelta(hours=2)))
    naive = datetime(2026, 12, 20, 12, 0, 0, 123456)
    assert unique_run_stamp(tmp_path, offset, ("database.dump",)) == "20261220T120000-123456Z"
    assert unique_run_stamp(tmp_path, naive, ("database.dump",)) == "20261220T120000-123456Z"


def test_normalize_utc_handles_naive_aware_and_default() -> None:
    naive = datetime(2026, 12, 20, 12, 0, 0, 123456)
    offset = datetime(2026, 12, 20, 14, 0, 0, 123456, tzinfo=timezone(timedelta(hours=2)))
    assert normalize_utc(naive) == datetime(2026, 12, 20, 12, 0, 0, 123456, tzinfo=UTC)
    assert normalize_utc(offset) == datetime(2026, 12, 20, 12, 0, 0, 123456, tzinfo=UTC)
    assert normalize_utc().tzinfo == UTC


def test_unique_run_stamp_skips_manifest_collision(tmp_path: Path) -> None:
    (tmp_path / "20261220T120000-123456Z-manifest.json").write_text("{}", encoding="utf-8")
    assert unique_run_stamp(tmp_path, NOW, ("database.dump",)) == "20261220T120000-123456Z-1"


def test_unique_run_stamp_checks_every_artifact_name(tmp_path: Path) -> None:
    (tmp_path / "20261220T120000-123456Z-attachments.tar.gz").write_bytes(b"old")
    names = ("database.dump", "attachments.tar.gz")
    assert unique_run_stamp(tmp_path, NOW, names) == "20261220T120000-123456Z-1"


def test_unique_run_stamp_accepts_single_artifact_name(tmp_path: Path) -> None:
    (tmp_path / "20261220T120000-123456Z-database.dump").write_bytes(b"old")
    assert unique_run_stamp(tmp_path, NOW, "database.dump") == "20261220T120000-123456Z-1"


def test_unique_run_stamp_advances_past_existing_suffixes(tmp_path: Path) -> None:
    (tmp_path / "20261220T120000-123456Z-manifest.json").write_text("{}", encoding="utf-8")
    (tmp_path / "20261220T120000-123456Z-1-database.dump").write_bytes(b"old")
    (tmp_path / "20261220T120000-123456Z-2-attachments.tar.gz").write_bytes(b"old")
    names = ("database.dump", "attachments.tar.gz")
    assert unique_run_stamp(tmp_path, NOW, names) == "20261220T120000-123456Z-3"


def test_create_backup_normalizes_naive_now(tmp_path: Path) -> None:
    runner, _ = _dump_runner()
    result = _create(tmp_path, runner, now=datetime(2026, 12, 20, 12, 0, 0))
    assert result.created_at == datetime(2026, 12, 20, 12, 0, 0, tzinfo=UTC)


def test_create_backup_defaults_now_to_utc(tmp_path: Path) -> None:
    runner, _ = _dump_runner()
    result = _create(tmp_path, runner, now=None)
    assert result.created_at.tzinfo == UTC


def test_create_backup_keeps_operator_pgpassword_without_dsn_password(tmp_path: Path) -> None:
    runner, calls = _dump_runner()
    _create(
        tmp_path,
        runner,
        facts=DatabaseFacts(database="appdb"),
        environ={"PGPASSWORD": "operator"},
    )
    assert calls[0][1]["env"] == {"PGPASSWORD": "operator"}


def test_create_backup_manifest_parity_for_host_shaped_flows(tmp_path: Path) -> None:
    runner_a, _ = _dump_runner()
    runner_b, _ = _dump_runner()
    first = _create(
        tmp_path / "a",
        runner_a,
        manifest_extras=lambda context: {"attachments": {"file_count": 1}},
    )
    second = _create(
        tmp_path / "b",
        runner_b,
        manifest_extras=lambda context: {"databases": [{"name": "outbox"}]},
    )
    assert first.dump.sha256 == second.dump.sha256
    envelope_a = {key: first.manifest[key] for key in ENVELOPE_FIELDS}
    envelope_b = {key: second.manifest[key] for key in ENVELOPE_FIELDS}
    assert envelope_a == envelope_b
