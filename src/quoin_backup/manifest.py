"""The manifest common envelope, shared by every host.

Only the envelope is owned here. Host payload fields (dump, attachments,
databases ...) are merged as-is and never renamed.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from quoin_backup.config import MANIFEST_ENVELOPE_VERSION
from quoin_backup.errors import BackupError

ENVELOPE_FIELDS = (
    "format_version",
    "app_version",
    "created_at",
    "method",
    "separate_custody",
)


@dataclass(frozen=True)
class SeparateCustodyItem:
    """One item that must be backed up separately from the set."""

    name: str
    kind: str
    note: str

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "kind": self.kind, "note": self.note}


def utc_timestamp(value: datetime) -> str:
    """UTC ISO-8601 with microseconds and a Z suffix."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


@dataclass(frozen=True)
class ManifestEnvelope:
    """The common manifest fields every host emits."""

    app_version: str
    method: str
    format_version: int = MANIFEST_ENVELOPE_VERSION
    separate_custody: tuple[SeparateCustodyItem, ...] = ()

    def as_dict(self, created_at: datetime) -> dict[str, Any]:
        """Render the envelope in its stable field order."""
        return {
            "format_version": self.format_version,
            "app_version": self.app_version,
            "created_at": utc_timestamp(created_at),
            "method": self.method,
            "separate_custody": [item.to_dict() for item in self.separate_custody],
        }


def build_manifest(
    envelope: ManifestEnvelope,
    *,
    created_at: datetime,
    entries: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Envelope fields first, then host payload fields in insertion order.

    A host entry may not shadow an envelope field.
    """
    manifest = envelope.as_dict(created_at)
    if entries is None:
        return manifest
    collisions = sorted(set(entries) & set(ENVELOPE_FIELDS))
    if collisions:
        raise BackupError("manifest field(s) reserved by the envelope: " + ", ".join(collisions))
    manifest.update(entries)
    return manifest


def manifest_json(manifest: Mapping[str, Any]) -> str:
    """Stable on-disk JSON: two-space indent and a trailing newline."""
    return json.dumps(manifest, indent=2) + "\n"
