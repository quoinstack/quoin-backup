"""Scrub credentials out of text that may reach logs, stderr or manifests."""

from __future__ import annotations

import re
from urllib.parse import quote, quote_plus

_PERCENT_ESCAPE = re.compile(r"%([0-9A-Fa-f]{2})")


def _hex_digit_pattern(char: str) -> str:
    """Match one hex digit in either case (its value must stay the same)."""
    if char.isdigit():
        return char
    return f"[{char.lower()}{char.upper()}]"


def _encoded_pattern(encoded: str) -> re.Pattern[str]:
    """A regex matching *encoded* with any percent-hex case variation."""
    parts: list[str] = []
    index = 0
    for match in _PERCENT_ESCAPE.finditer(encoded):
        parts.append(re.escape(encoded[index : match.start()]))
        parts.append("%")
        parts.extend(_hex_digit_pattern(char) for char in match.group(1))
        index = match.end()
    parts.append(re.escape(encoded[index:]))
    return re.compile("".join(parts))


def _redaction_forms(secret: str) -> list[tuple[int, str | re.Pattern[str]]]:
    forms: list[tuple[int, str | re.Pattern[str]]] = [(len(secret), secret)]
    for encoded in {quote(secret, safe=""), quote_plus(secret)}:
        forms.append((len(encoded), _encoded_pattern(encoded)))
    return forms


def redact_secret(text: str, *secrets: str | None) -> str:
    """Replace each secret and its percent-encoded forms with a marker.

    Covers the raw value and the shapes it takes inside a URL (quote and
    quote_plus), with every percent-hex digit matched case-insensitively so
    upper-, lower- and mixed-case encodings all redact. Forms are applied
    longest first so a shorter form can never partially eat a longer match.
    """
    forms: list[tuple[int, str | re.Pattern[str]]] = []
    for secret in secrets:
        if not secret:
            continue
        forms.extend(_redaction_forms(secret))
    for _, form in sorted(forms, key=lambda item: item[0], reverse=True):
        if isinstance(form, str):
            text = text.replace(form, "***")
        else:
            text = form.sub("***", text)
    return text
