from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from quoin_backup import BackupError, BackupStaging, ensure_output_dir, hash_file


def test_hash_file(tmp_path: Path) -> None:
    path = tmp_path / "artifact.bin"
    path.write_bytes(b"abc")
    digest = hash_file(path)
    assert digest.path == path
    assert digest.sha256 == hashlib.sha256(b"abc").hexdigest()
    assert digest.size_bytes == 3


def test_hash_file_missing(tmp_path: Path) -> None:
    with pytest.raises(BackupError, match="could not read backup file"):
        hash_file(tmp_path / "missing.bin")


def test_ensure_output_dir_creates_nested(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b"
    assert ensure_output_dir(target) == target
    assert target.is_dir()


def test_ensure_output_dir_rejects_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "file"
    target.write_text("x", encoding="utf-8")
    monkeypatch.setattr(Path, "mkdir", lambda self, **kwargs: None)
    with pytest.raises(BackupError, match="not a directory"):
        ensure_output_dir(target)


def test_ensure_output_dir_wraps_mkdir_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(self: Path, **kwargs: object) -> None:
        raise OSError("denied")

    monkeypatch.setattr(Path, "mkdir", fail)
    with pytest.raises(BackupError, match="could not create backup output directory"):
        ensure_output_dir(tmp_path / "target")


def test_staging_publish_and_cleanup(tmp_path: Path) -> None:
    staging = BackupStaging(tmp_path)
    staged = staging.stage("artifact.bin")
    staged.write_bytes(b"data")
    final = tmp_path / "artifact.bin"
    digest = staging.publish(staged, final)
    assert not staged.exists()
    assert final.read_bytes() == b"data"
    assert digest.sha256 == hashlib.sha256(b"data").hexdigest()
    assert digest.size_bytes == 4
    staging.cleanup()
    assert not final.exists()


def test_staging_cleanup_tolerates_missing(tmp_path: Path) -> None:
    BackupStaging(tmp_path).cleanup()


def test_staging_publish_error_is_wrapped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    staging = BackupStaging(tmp_path)
    staged = staging.stage("artifact.bin")
    staged.write_bytes(b"data")

    def fail(src: Path, dst: Path) -> None:
        raise OSError("rename failed")

    monkeypatch.setattr("quoin_backup.staging.os.replace", fail)
    with pytest.raises(BackupError, match="could not publish artifact.bin"):
        staging.publish(staged, tmp_path / "artifact.bin")
