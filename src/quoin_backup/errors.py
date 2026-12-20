"""The one error type a failed backup run raises."""

from __future__ import annotations


class BackupError(Exception):
    """A backup run failed; no complete backup set was produced."""
