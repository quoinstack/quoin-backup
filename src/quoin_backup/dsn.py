"""Database connection facts parsed without a third-party driver."""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import quote, unquote, urlsplit

from quoin_backup.errors import BackupError

_PG_SCHEMES = frozenset({"postgres", "postgresql"})


@dataclass(frozen=True)
class DatabaseFacts:
    """Connection facts for one PostgreSQL database.

    The password is excluded from the dataclass repr, so a repr in a log
    line or traceback cannot leak it.
    """

    database: str
    host: str | None = None
    port: int | None = None
    username: str | None = None
    password: str | None = field(default=None, repr=False)

    @classmethod
    def from_dsn(cls, dsn: str) -> DatabaseFacts:
        """Parse a PostgreSQL URL, with or without a driver suffix.

        Accepts postgresql:// and postgres:// (for example
        postgresql+psycopg://); the driver suffix is ignored because the
        producer passes discrete connection flags. Errors never echo the
        DSN, because the DSN may carry a password.
        """
        try:
            parts = urlsplit(dsn)
        except ValueError as exc:
            raise BackupError("invalid PostgreSQL connection URL") from exc
        base_scheme, separator, driver = parts.scheme.partition("+")
        if base_scheme not in _PG_SCHEMES:
            raise BackupError(
                "invalid PostgreSQL connection URL: expected a postgresql:// or "
                "postgres:// scheme (a driver suffix such as postgresql+psycopg "
                "is allowed)"
            )
        if separator and not driver:
            raise BackupError("invalid PostgreSQL connection URL: the driver suffix is empty")
        database = unquote(parts.path.lstrip("/")) if parts.path else ""
        if not database:
            raise BackupError(
                "the PostgreSQL connection URL names no database; refusing to back up"
            )
        try:
            port = parts.port
        except ValueError as exc:
            raise BackupError(
                "invalid PostgreSQL connection URL: the port is not a number"
            ) from exc
        return cls(
            database=database,
            host=unquote(parts.hostname) if parts.hostname else None,
            port=port,
            username=unquote(parts.username) if parts.username else None,
            password=unquote(parts.password) if parts.password else None,
        )

    @property
    def safe_dsn(self) -> str:
        """The DSN with any password replaced by a marker, for messages."""
        userinfo = ""
        if self.username:
            userinfo = quote(self.username, safe="")
            if self.password:
                userinfo += ":***"
            userinfo += "@"
        elif self.password:
            userinfo = ":***@"
        host = self.host or ""
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        port = f":{self.port}" if self.port is not None else ""
        return f"postgresql://{userinfo}{host}{port}/{quote(self.database, safe='')}"
