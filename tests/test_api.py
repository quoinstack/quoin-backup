from __future__ import annotations

import tomllib
from importlib.metadata import version
from pathlib import Path

import quoin_backup


def test_version_comes_from_installed_metadata() -> None:
    assert quoin_backup.__version__ == version("quoin-backup")


def test_version_matches_pyproject() -> None:
    pyproject = Path(__file__).parents[1] / "pyproject.toml"
    metadata = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    assert quoin_backup.__version__ == metadata["project"]["version"]


def test_every_export_exists() -> None:
    assert len(quoin_backup.__all__) == len(set(quoin_backup.__all__))
    for name in quoin_backup.__all__:
        assert hasattr(quoin_backup, name), name


def test_unique_stamp_helpers_are_exported() -> None:
    assert "unique_run_stamp" in quoin_backup.__all__
    assert "normalize_utc" in quoin_backup.__all__


def test_backup_error_is_an_exception() -> None:
    assert issubclass(quoin_backup.BackupError, Exception)
