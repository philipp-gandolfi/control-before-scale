"""A restart behaves like one long run (C5 v3, O28; ADR-019).

The C2 release gates run once more here, unchanged, on `Restarting`: the receiver is built again from the SQL store
before every message, as a new process would build it, and handles the message in one transaction. Earlier texts of a
thread are not in the store; they come back from a fake mailbox that holds what the gate delivered. One gate stays
with the memory twin: that no file is written, which a store writes by design.

A scripted thread (our request, the answers, a line copied from the thread without a quote marker, a forward, a
second delivery, a collision) then runs through memory and through `Restarting`, and every outcome and every work item
must be the same.
"""

import datetime as dt
import inspect
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import test_release_gates as gates
from mails import raw
from receiving import BOX, NOW
from receiving import receiver as build

from emh.adapters.sql.sqlite import SqliteStore
from emh.adapters.sql.state import WorkItemTable, receiving_state
from emh.inbound.pipeline import Outcome, Receiver

MEMORY_ONLY = {"no_file_is_written_outside_the_process"}


class Restarting:
    """A receiver that a new process builds again from the store before every message."""

    def __init__(self, path: Path, *args: Any, **kwargs: Any) -> None:
        self._path, self._args, self._kwargs = path, args, kwargs
        self._mailbox: dict[tuple[str, str], bytes] = {}
        self._reader = SqliteStore(path)
        self.config = build(*args, **kwargs).config  # the configuration file: a gate may change it, a restart keeps it
        self.restarts = 0
        self.rereads = 0

    def close(self) -> None:
        self._reader.close()

    def _read(self, box: str, immutable_id: str) -> bytes | None:
        self.rereads += 1
        return self._mailbox.get((box, immutable_id))

    def _run(self, call: Callable[[Receiver], Any]) -> Any:
        store = SqliteStore(self._path)
        try:
            r = build(*self._args, state=receiving_state(store), mail=self._read, **self._kwargs)
            r.config = self.config
            self.restarts += 1
            with store.transaction():
                return call(r)
        finally:
            store.close()

    def receive(self, data: bytes, box: str, immutable_id: str, at: dt.datetime) -> Outcome:
        self._mailbox[(box, immutable_id)] = data
        return self._run(lambda r: r.receive(data, box, immutable_id, at))  # type: ignore[no-any-return]

    def sent(self, data: bytes, box: str, immutable_id: str, **kwargs: Any) -> Any:
        self._mailbox[(box, immutable_id)] = data
        return self._run(lambda r: r.sent(data, box, immutable_id, **kwargs))

    @property
    def items(self) -> WorkItemTable:
        return WorkItemTable(self._reader)

    def __getattr__(self, name: str) -> Any:  # the rest of the configuration: markers
        return getattr(build(*self._args, **self._kwargs), name)


@pytest.fixture
def restarting(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[list[Restarting]]:
    made: list[Restarting] = []

    def factory(*args: Any, **kwargs: Any) -> Restarting:
        r = Restarting(tmp_path / f"state-{len(made)}.sqlite", *args, **kwargs)
        made.append(r)
        return r

    monkeypatch.setattr(gates, "receiver", factory)
    yield made
    for r in made:
        r.close()


@pytest.mark.parametrize("gate", sorted(set(gates.GATES) - MEMORY_ONLY))
def test_the_release_gate_holds_with_a_restart_before_every_message(gate: str, restarting: list[Restarting]) -> None:
    run = getattr(gates, f"test_release_gate_{gate}")
    assert not inspect.signature(run).parameters
    run()
    assert sum(r.restarts for r in restarting) >= 1  # a gate may build one receiver only to read its markers


def _script() -> list[tuple[str, dict[str, Any]]]:
    long = "Please find attached the commercial invoice for the December shipment, signed and complete. " * 2
    request = raw(
        text=f"Please send the commercial invoice for S900000010.\n{long}",
        subject="S900000010 commercial invoice",
        sender="jd@kinward-model.example.org",
        message_id="<rq-1@kinward-model.example.org>",
        auth=None,
    )
    return [
        ("sent", {"data": request, "box": BOX, "iid": "AAMk-S1", "request_type": "commercial_invoice"}),
        ("receive", {"data": raw(text="Where is S900000010? Thanks", message_id="<a-1@kelmora.example.net>"), "iid": "AAMk-1"}),
        (
            "receive",
            {
                "data": raw(
                    text=f"Not yet, sorry.\n{long}\n\nOn Mon, Nov 30, 2026 at 9:00 AM Desk wrote:\n> {long}",
                    subject="Re: S900000010 commercial invoice",
                    message_id="<a-2@kelmora.example.net>",
                    in_reply_to="<rq-1@kinward-model.example.org>",
                    references="<rq-1@kinward-model.example.org>",
                ),
                "iid": "AAMk-2",
            },
        ),
        (
            "receive",
            {
                "data": raw(
                    text=f"{long}\nHere it is.",
                    subject="Re: S900000010 commercial invoice",
                    message_id="<a-3@kelmora.example.net>",
                    in_reply_to="<a-2@kelmora.example.net>",
                    references="<rq-1@kinward-model.example.org> <a-2@kelmora.example.net>",
                    attachments=[("commercial_invoice.pdf", "application/pdf", b"MODEL")],
                ),
                "iid": "AAMk-3",
            },
        ),
        (
            "receive",
            {"data": raw(text=f"Invoice\n\n{long}", subject="Invoice", message_id="<a-4@kelmora.example.net>"), "iid": "AAMk-4"},
        ),
        (
            "receive",
            {
                "data": raw(
                    text=f"FYI\n---------- Forwarded message ---------\nFrom: Nella\nDate: Mon\nSubject: Invoice\nTo: Desk\n\n"
                    f"Invoice\n\n{long}",
                    subject="Fwd: Invoice",
                    message_id="<f-1@kelmora.example.net>",
                ),
                "iid": "AAMk-5",
            },
        ),
        ("receive", {"data": raw(text="Where is S900000010? Thanks", message_id="<a-1@kelmora.example.net>"), "iid": "AAMk-6"}),
        ("receive", {"data": raw(text="Another text, same ID", message_id="<a-1@kelmora.example.net>"), "iid": "AAMk-7"}),
    ]


def _replay(r: Any) -> list[Any]:
    out: list[Any] = []
    for kind, step in _script():
        if kind == "sent":
            out.append(r.sent(step["data"], step["box"], step["iid"], request_type=step["request_type"]))
            continue
        o: Outcome = r.receive(step["data"], step.get("box", BOX), step["iid"], NOW)
        draft = None if o.draft is None else o.draft.row
        link = None if o.link is None else o.link
        out.append(
            (
                o.workitem.to_obj(),
                o.new_item,
                o.review_reasons,
                o.risk_reasons,
                link,
                draft,
                o.followed_up,
                o.forward_of,
                o.proposals,
            )
        )
    return out


def test_a_restarted_receiver_decides_every_message_as_one_long_run(restarting: list[Restarting], tmp_path: Path) -> None:
    memory = build()
    stored = Restarting(tmp_path / "script.sqlite")
    restarting.append(stored)
    assert _replay(stored) == _replay(memory)
    assert [i.to_obj() for i in stored.items.values()] == [i.to_obj() for i in memory.items.values()]
    assert stored.restarts == len(_script()) and stored.rereads >= 2  # earlier texts came from the mailbox again
