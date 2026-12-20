"""Scrub credentials out of text that may reach logs, stderr or manifests."""

from __future__ import annotations

import re
from urllib.parse import quote, quote_plus

_PERCENT_ESCAPE = re.compile(r"%[0-9A-F]{2}")


def _encoded_forms(secret: str) -> set[str]:
    forms: set[str] = set()
    for encoded in (quote(secret, safe=""), quote_plus(secret)):
        forms.add(encoded)
        forms.add(_PERCENT_ESCAPE.sub(lambda match: match.group(0).lower(), encoded))
    return forms


def redact_secret(text: str, *secrets: str | None) -> str:
    """Replace each secret and its percent-encoded forms with a marker.

    Covers the raw value and the shapes it takes inside a URL (quote and
    quote_plus, upper- and lower-case hex), longest form first so a shorter
    form can never partially eat a longer match.
    """
    forms: set[str] = set()
    for secret in secrets:
        if not secret:
            continue
        forms.add(secret)
        forms.update(_encoded_forms(secret))
    for form in sorted(forms, key=len, reverse=True):
        text = text.replace(form, "***")
    return text
