"""C5: the real allow-and-deny call of T3 from the runtime identity (Design 5.10)."""

import dataclasses
import json
from collections.abc import Callable

import azure.functions as func
import pytest
from app_support import MAILBOX, MAILBOX_ID, OTHER, OTHER_ID

import function_app
from emh.app.probe import rbac
from emh.inbound.ports import DeniedError, TransientError


def _graph(
    denied: set[str], broken: set[str] | None = None
) -> tuple[Callable[[str, dict[str, str]], dict[str, object]], list[tuple[str, dict[str, str]]]]:
    seen: list[tuple[str, dict[str, str]]] = []

    def get_json(path: str, params: dict[str, str]) -> dict[str, object]:
        seen.append((path, dict(params)))
        object_id = path.split("/")[2]
        if object_id in (broken or set()):
            raise TransientError("503")
        if object_id in denied:
            raise DeniedError("403")
        return {"id": "AAMkAD-MODEL-inbox"}

    return get_json, seen


def test_the_pilot_is_allowed_and_the_control_denied() -> None:
    get_json, seen = _graph(denied={OTHER_ID})
    results = rbac(get_json, {MAILBOX: MAILBOX_ID}, {OTHER: OTHER_ID})
    assert [(r.code, r.expected, r.found, r.passed) for r in results] == [
        (MAILBOX, "allowed", "allowed", True),
        (OTHER, "denied", "denied", True),
    ]
    assert seen == [
        (f"/users/{MAILBOX_ID}/mailFolders/inbox", {"$select": "id"}),
        (f"/users/{OTHER_ID}/mailFolders/inbox", {"$select": "id"}),
    ]


def test_a_broad_grant_shows_as_an_allowed_control_and_an_error_keeps_its_type() -> None:
    get_json, _ = _graph(denied=set(), broken={MAILBOX_ID})
    first, second = rbac(get_json, {MAILBOX: MAILBOX_ID}, {OTHER: OTHER_ID})
    assert (first.found, first.error, first.passed) == ("error", "TransientError", False)
    assert (second.found, second.passed) == ("allowed", False)


def test_the_probe_function_answers_409_unless_every_verdict_holds(
    parts: function_app.Parts, monkeypatch: pytest.MonkeyPatch
) -> None:
    get_json, _ = _graph(denied={OTHER_ID})
    monkeypatch.setattr(parts.reader, "get_json", get_json)
    parts.settings = dataclasses.replace(parts.settings, control={OTHER: OTHER_ID})
    req = func.HttpRequest("GET", "https://emh-model.example.com/api/ops/rbac-probe", body=b"")
    probe = function_app.rbac_probe.build().get_user_function()
    answer = probe(req)
    assert answer.status_code == 200
    assert [r["found"] for r in json.loads(answer.get_body())] == ["allowed", "denied"]
    broken, _ = _graph(denied=set())
    monkeypatch.setattr(parts.reader, "get_json", broken)
    assert probe(req).status_code == 409  # a control mailbox that is allowed: RBAC does not hold
    parts.settings = dataclasses.replace(parts.settings, mailboxes={}, control={})
    assert probe(req).status_code == 409  # nothing probed is no pass


def test_without_a_control_mailbox_the_probe_fails() -> None:
    """EM17 G-F65: a tenant-wide Mail.Read passes every pilot read; only a control mailbox shows it."""
    get_json, _ = _graph(denied=set())
    results = rbac(get_json, {MAILBOX: MAILBOX_ID}, {})
    assert [(r.code, r.passed, r.error) for r in results] == [(MAILBOX, True, None), ("-", False, "control_set_empty")]
