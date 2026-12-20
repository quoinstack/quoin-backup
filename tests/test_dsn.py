from __future__ import annotations

import pytest

from quoin_backup import BackupError, DatabaseFacts


def test_from_dsn_parses_and_decodes() -> None:
    facts = DatabaseFacts.from_dsn("postgresql://us%40er:p%40ss%20word@db.example:5433/my%2Ddb")
    assert facts.database == "my-db"
    assert facts.host == "db.example"
    assert facts.port == 5433
    assert facts.username == "us@er"
    assert facts.password == "p@ss word"


def test_from_dsn_accepts_postgres_scheme_without_authority() -> None:
    facts = DatabaseFacts.from_dsn("postgres:///appdb")
    assert facts.database == "appdb"
    assert facts.host is None
    assert facts.port is None
    assert facts.username is None
    assert facts.password is None


def test_from_dsn_without_password() -> None:
    facts = DatabaseFacts.from_dsn("postgresql://app@db.example/appdb")
    assert facts.username == "app"
    assert facts.password is None


def test_from_dsn_rejects_missing_database() -> None:
    with pytest.raises(BackupError, match="names no database"):
        DatabaseFacts.from_dsn("postgresql://user:secret@db.example")


def test_from_dsn_rejects_wrong_scheme() -> None:
    with pytest.raises(BackupError, match="postgresql:// or postgres://"):
        DatabaseFacts.from_dsn("mysql://user:secret@db.example/appdb")


def test_from_dsn_rejects_bad_port() -> None:
    with pytest.raises(BackupError, match="port is not a number"):
        DatabaseFacts.from_dsn("postgresql://db.example:notaport/appdb")


def test_from_dsn_rejects_unparseable_url() -> None:
    with pytest.raises(BackupError, match="invalid PostgreSQL connection URL"):
        DatabaseFacts.from_dsn("postgresql://[::1/appdb")


def test_password_is_absent_from_repr() -> None:
    facts = DatabaseFacts(database="appdb", username="app", password="hunter2")
    assert "hunter2" not in repr(facts)


def test_safe_dsn_hides_password() -> None:
    facts = DatabaseFacts(
        database="appdb", host="db.example", port=5432, username="app", password="hunter2"
    )
    assert facts.safe_dsn == "postgresql://app:***@db.example:5432/appdb"
    assert "hunter2" not in facts.safe_dsn


def test_safe_dsn_with_password_but_no_username() -> None:
    facts = DatabaseFacts(database="appdb", password="hunter2")
    assert facts.safe_dsn == "postgresql://:***@/appdb"


def test_safe_dsn_brackets_ipv6_host_and_omits_port() -> None:
    facts = DatabaseFacts(database="appdb", host="2001:db8::1", username="app")
    assert facts.safe_dsn == "postgresql://app@[2001:db8::1]/appdb"


@pytest.mark.parametrize(
    "dsn",
    [
        "postgresql+psycopg://app:secret@db.example:5432/appdb",
        "postgres+asyncpg://app@db.example/appdb",
        "postgresql+psycopg2://app@db.example/appdb",
    ],
)
def test_from_dsn_accepts_postgres_driver_suffix(dsn: str) -> None:
    facts = DatabaseFacts.from_dsn(dsn)
    assert facts.database == "appdb"
    assert facts.host == "db.example"
    assert facts.username == "app"


@pytest.mark.parametrize(
    "dsn", ["mysql+asyncmy://app:secret@db.example/appdb", "sqlite+aiosqlite:///app.db"]
)
def test_from_dsn_rejects_non_postgres_driver_suffix(dsn: str) -> None:
    with pytest.raises(BackupError, match="expected a postgresql:// or postgres://"):
        DatabaseFacts.from_dsn(dsn)


def test_from_dsn_rejects_empty_driver_suffix() -> None:
    with pytest.raises(BackupError, match="driver suffix is empty"):
        DatabaseFacts.from_dsn("postgresql+://db.example/appdb")
