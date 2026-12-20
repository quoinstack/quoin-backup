from __future__ import annotations

from pathlib import Path

import pytest

from quoin_backup import BackupError, discovery, resolve_output_dir, resolve_pg_dump


def test_resolve_pg_dump_prefers_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def fake_which(candidate: str) -> str:
        seen.append(candidate)
        return f"/bin/{candidate}"

    monkeypatch.setattr(discovery.shutil, "which", fake_which)
    resolved = resolve_pg_dump(
        "explicit", env_var="HOST_PG_DUMP", environ={"HOST_PG_DUMP": "from-env"}
    )
    assert resolved == "/bin/explicit"
    assert seen == ["explicit"]


def test_resolve_pg_dump_uses_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(discovery.shutil, "which", lambda candidate: f"/bin/{candidate}")
    resolved = resolve_pg_dump(None, env_var="HOST_PG_DUMP", environ={"HOST_PG_DUMP": "from-env"})
    assert resolved == "/bin/from-env"


def test_resolve_pg_dump_falls_back_to_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(discovery.shutil, "which", lambda candidate: f"/bin/{candidate}")
    assert resolve_pg_dump(None, environ={}) == "/bin/pg_dump"


def test_resolve_pg_dump_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(discovery.shutil, "which", lambda candidate: None)
    with pytest.raises(BackupError, match="HOST_PG_DUMP"):
        resolve_pg_dump(None, env_var="HOST_PG_DUMP", environ={})


def test_resolve_output_dir_prefers_explicit() -> None:
    explicit = Path("chosen")
    assert resolve_output_dir(explicit, env_var="HOST_DIR", environ={"HOST_DIR": "env"}) == explicit


def test_resolve_output_dir_uses_environment() -> None:
    assert resolve_output_dir(None, env_var="HOST_DIR", environ={"HOST_DIR": "from-env"}) == Path(
        "from-env"
    )


def test_resolve_output_dir_defaults_under_cwd(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    assert resolve_output_dir(None, environ={}) == tmp_path / "data" / "backups"


def test_resolve_output_dir_uses_host_default() -> None:
    default = Path("host-default")
    assert resolve_output_dir(None, environ={}, default=default) == default
