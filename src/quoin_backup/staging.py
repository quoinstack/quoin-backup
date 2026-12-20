"""Staged writes, hashing and atomic publication for backup artifacts."""

from __future__ import annotations

import contextlib
import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from quoin_backup.errors import BackupError


@dataclass(frozen=True)
class FileDigest:
    """A published file with its SHA-256 and size."""

    path: Path
    sha256: str
    size_bytes: int


def ensure_output_dir(output_dir: Path) -> Path:
    """Create the output directory if needed and require a directory."""
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise BackupError(f"could not create backup output directory {output_dir}: {exc}") from exc
    if not output_dir.is_dir():
        raise BackupError(f"backup output path is not a directory: {output_dir}")
    return output_dir


def hash_file(path: Path) -> FileDigest:
    """SHA-256 hex digest and byte size of a file."""
    digest = hashlib.sha256()
    size = 0
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
                size += len(chunk)
    except OSError as exc:
        raise BackupError(f"could not read backup file {path.name}: {exc}") from exc
    return FileDigest(path=path, sha256=digest.hexdigest(), size_bytes=size)


class BackupStaging:
    """Track staged and published files so a failed run cleans up after itself.

    The manifest is published last: a set without a manifest is incomplete
    and must not be restored.
    """

    def __init__(self, output_dir: Path) -> None:
        self._output_dir = ensure_output_dir(output_dir)
        self._staged: list[Path] = []
        self._published: list[Path] = []

    @property
    def output_dir(self) -> Path:
        """The directory this staging session writes into."""
        return self._output_dir

    def stage(self, final_name: str) -> Path:
        """Reserve and return a hidden temporary path for final_name."""
        staged = self._output_dir / f".{final_name}.tmp"
        self._staged.append(staged)
        return staged

    def publish(self, staged: Path, final: Path) -> FileDigest:
        """Hash a staged file, atomically rename it into place and record it."""
        digest = hash_file(staged)
        try:
            os.replace(staged, final)
        except OSError as exc:
            raise BackupError(f"could not publish {final.name}: {exc}") from exc
        self._published.append(final)
        return FileDigest(path=final, sha256=digest.sha256, size_bytes=digest.size_bytes)

    def cleanup(self) -> None:
        """Remove this run's staged and already-published files."""
        for partial in [*self._staged, *self._published]:
            with contextlib.suppress(OSError):
                partial.unlink(missing_ok=True)
