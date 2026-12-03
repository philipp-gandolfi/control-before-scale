"""C5: redaction before every exporter (Design 5.7, "no body, no address"; EM08-88). MODEL values only (RFC 2606)."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from emh.obs import redact
from emh.obs.redact import REDACTED, Kind

ADDRESS = "clerk.model@example.com"
SUBJECT = "Re: MODEL invoice 4711 for container MSCU1234565"
GUID = "7f3c2b1a-0d4e-4f5a-8b6c-1d2e3f4a5b6c"


def test_only_named_fields_pass() -> None:
    out = redact.attributes(
        {"mailbox": "OCEAN-IMPORT-HOU01", "items": 3, "subject": SUBJECT, "body": "MODEL text", "from": ADDRESS, "to": ADDRESS}
    )
    assert out == {"mailbox": "OCEAN-IMPORT-HOU01", "items": 3}
    assert redact.attributes(None) == {}


def test_a_named_field_without_its_shape_is_redacted() -> None:
    out = redact.attributes({"reason": SUBJECT, "mailbox": ADDRESS, "key_hash": "not hex", "items": -1, "frozen": "yes"})
    assert out == {"reason": REDACTED, "mailbox": REDACTED, "key_hash": REDACTED, "items": REDACTED, "frozen": REDACTED}


@pytest.mark.parametrize(
    ("kind", "good", "bad"),
    [
        (Kind.CODE, "delta.page", ["Delta.Page", "x" * 129, "a b", ADDRESS, 7]),
        (Kind.MAILBOX, "OCEAN-IMPORT-HOU01", ["ocean", ADDRESS, "A" * 33, "-A1"]),
        (Kind.HASH, "ab" * 32, ["AB" * 32, "abc", "g" * 64, "a" * 65]),
        (Kind.UUID, GUID, [GUID.upper(), GUID[:-1], "x"]),
        (Kind.HTTP_METHOD, "PATCH", ["DELETE", "patch", 1]),
        (Kind.TIME, "2026-11-29T13:00:00.123Z", ["2026-11-29T13:00:00+00:00", "2026-11-29", "٢026-11-29T13:00:00Z"]),
    ],
)
def test_each_string_kind_keeps_only_its_shape(kind: Kind, good: str, bad: list[object]) -> None:
    assert redact.value(kind, good) == good
    assert all(redact.value(kind, b) == REDACTED for b in bad)


def test_numbers_counts_and_flags() -> None:
    assert redact.value(Kind.COUNT, 0) == 0
    assert redact.value(Kind.COUNT, True) == REDACTED
    assert redact.value(Kind.COUNT, 1.5) == REDACTED
    assert redact.value(Kind.NUMBER, 1.5) == 1.5
    assert redact.value(Kind.NUMBER, 2) == 2
    assert redact.value(Kind.NUMBER, False) == REDACTED
    assert redact.value(Kind.NUMBER, "3") == REDACTED
    assert redact.value(Kind.FLAG, False) is False
    assert redact.value(Kind.FLAG, 0) == REDACTED


def test_a_url_keeps_its_template_only() -> None:
    url = f"https://Graph.Microsoft.com/v1.0/users/{ADDRESS}/messages/AAMkAD-MODEL%3D/$value?$select=subject#x"
    assert redact.url_template(url) == "https://graph.microsoft.com/v1.0/users/{id}/messages/{id}/$value"
    assert redact.url_template("https://user:secret@graph.microsoft.com:443/v1.0/subscriptions/" + GUID) == (
        "https://graph.microsoft.com/v1.0/subscriptions/{id}"
    )
    assert redact.url_template("https://graph.microsoft.com") == "https://graph.microsoft.com/"
    assert redact.url_template("ftp://example.com/x") == REDACTED
    assert redact.url_template(SUBJECT) == REDACTED
    assert redact.value(Kind.URL, "https://example.com/" + ADDRESS) == "https://example.com/{id}"
    assert redact.value(Kind.URL, 5) == REDACTED


def test_free_text_keeps_no_address_and_no_url() -> None:
    assert redact.text(f"GET https://graph.microsoft.com/v1.0/users/{ADDRESS}/messages") == (
        "GET https://graph.microsoft.com/v1.0/users/{id}/messages"
    )
    assert redact.text(f"mail from {ADDRESS} about it") == "mail from <address> about it"
    assert redact.text("delta.page") == "delta.page"


def test_a_code_or_its_fallback() -> None:
    assert redact.code("alarm", "x") == "alarm"
    assert redact.code(SUBJECT, "log.text") == "log.text"
    assert redact.code(None, "log.text") == "log.text"


@given(st.sampled_from(sorted(redact.FIELDS)), st.text(min_size=0, max_size=40), st.text(min_size=1, max_size=20))
def test_no_field_lets_an_address_through(key: str, left: str, domain: str) -> None:
    raw = f"{left}{ADDRESS}{domain}"
    out = redact.attributes({key: raw})
    assert "@" not in str(out[key])
