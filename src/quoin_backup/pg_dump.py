"""pg_dump version checks, argv construction and child environment."""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from quoin_backup.config import DEFAULT_PG_DUMP_ENV_VAR
from quoin_backup.dsn import DatabaseFacts
from quoin_backup.errors import BackupError
from quoin_backup.redaction import redact_secret

_PG_DUMP_VERSION_RE = re.compile(r"pg_dump \(PostgreSQL\) (\d+)")

Runner = Callable[..., subprocess.CompletedProcess[str]]


def _run_pg_dump(
    binary: str,
    argv: Sequence[str],
    *,
    secret: str | None = None,
    runner: Runner = subprocess.run,
    env: Mapping[str, str] | None = None,
    failure_label: str = "pg_dump",
) -> subprocess.CompletedProcess[str]:
    """Run pg_dump argv, mapping launch errors and failures to BackupError.

    Error text is redacted with *secret* before it reaches the exception.
    """
    kwargs: dict[str, object] = {
        "stdin": subprocess.DEVNULL,
        "capture_output": True,
        "text": True,
        "check": False,
    }
    if env is not None:
        kwargs["env"] = env
    try:
        completed = runner(argv, **kwargs)
    except OSError as exc:
        raise BackupError(f"could not run pg_dump ({binary}): {exc}") from exc
    if completed.returncode != 0:
        detail = redact_secret((completed.stderr or completed.stdout or "").strip(), secret)
        raise BackupError(
            f"{failure_label} failed with exit code {completed.returncode}"
            + (f": {detail}" if detail else "")
        )
    return completed


def pg_dump_major(
    binary: str,
    *,
    secret: str | None = None,
    runner: Runner = subprocess.run,
) -> int:
    """Major version of the pg_dump binary, parsed from --version."""
    completed = _run_pg_dump(
        binary,
        [binary, "--version"],
        secret=secret,
        runner=runner,
        failure_label="pg_dump --version",
    )
    match = _PG_DUMP_VERSION_RE.search(completed.stdout or "") or _PG_DUMP_VERSION_RE.search(
        completed.stderr or ""
    )
    if match is None:
        shown = redact_secret((completed.stdout or "").strip(), secret)
        raise BackupError(f"could not parse pg_dump version from --version output: {shown!r}")
    return int(match.group(1))


def check_pg_dump_major(
    binary: str,
    server_version_num: int,
    *,
    env_var: str = DEFAULT_PG_DUMP_ENV_VAR,
    secret: str | None = None,
    runner: Runner = subprocess.run,
) -> int:
    """Fail when pg_dump is older than the server major; return its major."""
    server_major = server_version_num // 10000
    dump_major = pg_dump_major(binary, secret=secret, runner=runner)
    if dump_major < server_major:
        raise BackupError(
            f"pg_dump major version {dump_major} cannot dump server major "
            f"{server_major} (pg_dump major must be >= the server major). "
            f"Point --pg-dump-bin (or {env_var}) at a pg_dump {server_major} "
            "or newer, or run the producer where one is installed."
        )
    return dump_major


def pg_dump_argv(
    binary: str,
    staged_path: Path,
    facts: DatabaseFacts,
    *,
    extra_args: Sequence[str] = (),
) -> list[str]:
    """Build pg_dump argv with no credential in it.

    The password rides in PGPASSWORD (see pg_dump_env), so process listings
    and error text echoing the command cannot leak it.
    """
    argv = [binary, "-Fc"]
    if facts.host:
        argv += ["-h", facts.host]
    if facts.port is not None:
        argv += ["-p", str(facts.port)]
    if facts.username:
        argv += ["-U", facts.username]
    argv += list(extra_args)
    argv += ["-d", facts.database, "-f", str(staged_path)]
    return argv


def pg_dump_env(
    facts: DatabaseFacts,
    *,
    environ: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Child environment for pg_dump: a copy of environ plus PGPASSWORD.

    An operator-provided PGPASSWORD is preserved when the DSN carries none.
    """
    env = dict(os.environ if environ is None else environ)
    if facts.password:
        env["PGPASSWORD"] = facts.password
    return env
