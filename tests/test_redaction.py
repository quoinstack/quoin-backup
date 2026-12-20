from __future__ import annotations

import re
from urllib.parse import quote, quote_plus

import pytest

from quoin_backup import redact_secret

_ESCAPE = re.compile(r"%([0-9A-Fa-f]{2})")


def _escape_case(encoded: str, mode: str) -> str:
    """Rewrite percent escapes as upper, lower or partially mixed case."""

    def replace(match: re.Match[str]) -> str:
        digits = match.group(1)
        if mode == "upper":
            return "%" + digits.upper()
        if mode == "lower":
            return "%" + digits.lower()
        mixed = ""
        for index, char in enumerate(digits):
            if char.isdigit():
                mixed += char
            elif index % 2:
                mixed += char.lower()
            else:
                mixed += char.upper()
        return "%" + mixed

    return _ESCAPE.sub(replace, encoded)


def test_raw_and_percent_encoded_forms_are_redacted() -> None:
    secret = "p@ss wörd"
    text = f"raw={secret} quoted={quote(secret, safe='')} plus={quote_plus(secret)}"
    redacted = redact_secret(text, secret)
    assert secret not in redacted
    assert quote(secret, safe="") not in redacted
    assert quote_plus(secret) not in redacted
    assert redacted.count("***") == 3


@pytest.mark.parametrize("mode", ["upper", "lower", "mixed"])
def test_percent_hex_case_variants_are_redacted(mode: str) -> None:
    secret = "a/b+ö"
    encoded = quote(secret, safe="")
    variant = _escape_case(encoded, mode)
    assert redact_secret(f"prefix {variant} suffix", secret) == "prefix *** suffix"


def test_every_case_variant_in_one_text() -> None:
    secret = "a/b+ö"
    encoded = quote(secret, safe="")
    variants = [
        secret,
        encoded,
        _escape_case(encoded, "upper"),
        _escape_case(encoded, "lower"),
        _escape_case(encoded, "mixed"),
    ]
    assert redact_secret(" | ".join(variants), secret) == " | ".join(["***"] * len(variants))


@pytest.mark.parametrize("char", ["/", "+", "@", " ", "%", "=", "ö"])
def test_each_special_character_encoding_is_redacted(char: str) -> None:
    secret = f"x{char}y"
    for encoded in {quote(secret, safe=""), quote_plus(secret)}:
        assert redact_secret(encoded, secret) == "***"


def test_overlapping_secrets_replace_the_longest_first() -> None:
    assert redact_secret("abcdef", "abc", "abcdef") == "***"


def test_short_secret_redacts_every_occurrence() -> None:
    assert redact_secret("a-a", "a") == "***-***"


def test_none_and_empty_secrets_are_ignored() -> None:
    assert redact_secret("unchanged", None, "") == "unchanged"


def test_text_without_secret_is_unchanged() -> None:
    assert redact_secret("nothing here", "absent") == "nothing here"
