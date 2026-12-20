from __future__ import annotations

import quoin_backup


def test_version() -> None:
    assert quoin_backup.__version__ == "0.1.0"


def test_every_export_exists() -> None:
    assert len(quoin_backup.__all__) == len(set(quoin_backup.__all__))
    for name in quoin_backup.__all__:
        assert hasattr(quoin_backup, name), name


def test_backup_error_is_an_exception() -> None:
    assert issubclass(quoin_backup.BackupError, Exception)
