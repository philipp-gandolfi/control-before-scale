"""C5: JSON logs with a correlation ID and only redacted fields (Design 5.9; Engineering Standard 6)."""

import json
import logging

from emh.inbound.ports import TransientError
from emh.obs import logs

ADDRESS = "clerk.model@example.com"
HASH = "c0ffee" * 10 + "c0ff"


def _record(msg: object, *args: object, extra: dict[str, object] | None = None, exc: BaseException | None = None) -> str:
    logger = logging.getLogger("emh.test")
    record = logger.makeRecord(
        "emh.test", logging.INFO, "x.py", 1, msg, args, None if exc is None else (type(exc), exc, exc.__traceback__), extra=extra
    )
    record.created = 1795957200.25  # 2026-11-29T13:00:00.250Z
    return logs.JsonFormatter().format(record)


def test_an_event_with_its_fields() -> None:
    out = json.loads(
        _record("delta.page", extra={"emh": {"mailbox": "OCEAN-IMPORT-HOU01", "items": 3, "subject": "MODEL", "reason": ADDRESS}})
    )
    assert out == {
        "at": "2026-11-29T13:00:00.250Z",
        "level": "INFO",
        "logger": "emh.test",
        "event": "delta.page",
        "mailbox": "OCEAN-IMPORT-HOU01",
        "items": 3,
        "reason": "<redacted>",
    }


def test_text_in_the_message_or_its_arguments_never_reaches_the_output() -> None:
    out = _record("mail from %s", ADDRESS)
    assert json.loads(out)["event"] == "log.text"
    assert "@" not in out
    assert json.loads(_record(f"mail from {ADDRESS}"))["event"] == "log.text"


def test_an_exception_keeps_its_type_and_places_never_its_message() -> None:
    try:
        raise TransientError(f"https://graph.microsoft.com/v1.0/users/{ADDRESS}/messages answered 503")
    except TransientError as exc:
        out = _record("delta.page_failed", exc=exc)
    parsed = json.loads(out)
    assert parsed["exception.type"] == "emh.inbound.ports.transienterror"
    (frame,) = parsed["exception.frames"]
    assert frame.startswith("test_obs_logs.py:test_an_exception_keeps_its_type_and_places_never_its_message:")
    assert "@" not in out
    assert "graph.microsoft.com" not in out


def test_the_correlation_id_is_bound_for_a_block() -> None:
    assert logs.correlation_id() is None
    with logs.correlation(HASH):
        assert json.loads(_record("sweep.start"))["correlation_id"] == HASH
        with logs.correlation("not a hash"):
            assert json.loads(_record("sweep.start"))["correlation_id"] == "<redacted>"
        assert logs.correlation_id() == HASH
    assert "correlation_id" not in json.loads(_record("sweep.start"))


def test_a_logger_name_that_is_not_a_code() -> None:
    record = logging.getLogger("x").makeRecord("Kinward Freight Ops", logging.WARNING, "x.py", 1, "delta.page", (), None)
    record.created = 0.0
    out = json.loads(logs.JsonFormatter().format(record))
    assert (out["logger"], out["level"], out["at"]) == ("emh", "WARNING", "1970-01-01T00:00:00.000Z")


def test_the_fields_of_a_record_are_only_its_extra() -> None:
    record = logging.getLogger("x").makeRecord(
        "x", logging.INFO, "x.py", 1, "e", (), None, extra={"emh": {"items": 1}, "other": 2}
    )
    assert logs.fields(record) == {"items": 1}
    plain = logging.getLogger("x").makeRecord("x", logging.INFO, "x.py", 1, "e", (), None, extra={"emh": "text"})
    assert logs.fields(plain) == {}
