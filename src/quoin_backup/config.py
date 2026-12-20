"""Defaults shared by the producer helpers.

Hosts pass their own environment variable names and defaults; these are
only the values used when a caller does not override them.
"""

from __future__ import annotations

DEFAULT_PG_DUMP_ENV_VAR = "QUOIN_PG_DUMP_BIN"
DEFAULT_BACKUP_DIR_ENV_VAR = "QUOIN_BACKUP_DIR"
DEFAULT_DUMP_NAME = "database.dump"
MANIFEST_ENVELOPE_VERSION = 1
