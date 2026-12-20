from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest

from quoin_backup import (
    ENVELOPE_FIELDS,
    BackupError,
    ManifestEnvelope,
    SeparateCustodyItem,
    build_manifest,
    manifest_json,
    utc_timestamp,
)

CREATED = datetime(2026, 12, 20, 12, 0, 0, 123456, tzinfo=UTC)


def test_utc_timestamp_treats_naive_datetime_as_utc() -> None:
    assert utc_timestamp(datetime(2026, 1, 2, 3, 4, 5, 123456)) == "2026-01-02T03:04:05.123456Z"


def test_utc_timestamp_converts_aware_datetime() -> None:
    aware = datetime(2026, 1, 2, 4, 4, 5, tzinfo=timezone(timedelta(hours=1)))
    assert utc_timestamp(aware) == "2026-01-02T03:04:05.000000Z"


def test_envelope_renders_common_fields_in_order() -> None:
    envelope = ManifestEnvelope(
        app_version="1.2.3",
        method="pg_dump -Fc",
        separate_custody=(SeparateCustodyItem("DATABASE_URL", "environment-variable", "note"),),
    )
    rendered = envelope.as_dict(CREATED)
    assert list(rendered) == list(ENVELOPE_FIELDS)
    assert rendered["format_version"] == 1
    assert rendered["created_at"] == "2026-12-20T12:00:00.123456Z"
    assert rendered["separate_custody"] == [
        {"name": "DATABASE_URL", "kind": "environment-variable", "note": "note"}
    ]


def test_build_manifest_merges_host_entries_after_envelope() -> None:
    envelope = ManifestEnvelope(app_version="1.2.3", method="pg_dump -Fc")
    manifest = build_manifest(
        envelope,
        created_at=CREATED,
        entries={"dump": {"file": "a.dump"}, "attachments": {"file_count": 2}},
    )
    assert list(manifest) == [*ENVELOPE_FIELDS, "dump", "attachments"]
    assert manifest["dump"] == {"file": "a.dump"}


def test_build_manifest_without_entries() -> None:
    envelope = ManifestEnvelope(app_version="1.2.3", method="pg_dump -Fc")
    assert build_manifest(envelope, created_at=CREATED) == envelope.as_dict(CREATED)


def test_build_manifest_rejects_reserved_entries() -> None:
    envelope = ManifestEnvelope(app_version="1.2.3", method="pg_dump -Fc")
    with pytest.raises(BackupError, match="created_at"):
        build_manifest(envelope, created_at=CREATED, entries={"created_at": "other"})


def test_manifest_json_is_indented_with_trailing_newline() -> None:
    assert manifest_json({"a": 1}) == '{\n  "a": 1\n}\n'
