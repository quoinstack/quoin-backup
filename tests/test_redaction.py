from __future__ import annotations

from urllib.parse import quote, quote_plus

from quoin_backup import redact_secret


def test_raw_and_percent_encoded_forms_are_redacted() -> None:
    secret = "p@ss wörd"
    text = f"raw={secret} quoted={quote(secret, safe='')} plus={quote_plus(secret)}"
    redacted = redact_secret(text, secret)
    assert secret not in redacted
    assert quote(secret, safe="") not in redacted
    assert quote_plus(secret) not in redacted
    assert redacted.count("***") == 3


def test_lowercase_percent_hex_is_redacted() -> None:
    secret = "päss"
    encoded = quote(secret, safe="")
    assert encoded != encoded.lower()
    assert redact_secret(f"x={encoded.lower()}", secret) == "x=***"


def test_none_and_empty_secrets_are_ignored() -> None:
    assert redact_secret("unchanged", None, "") == "unchanged"


def test_text_without_secret_is_unchanged() -> None:
    assert redact_secret("nothing here", "absent") == "nothing here"


def test_longest_form_is_replaced_first() -> None:
    secret = "a+b"
    plus = quote_plus(secret)
    assert redact_secret(plus, secret) == "***"
