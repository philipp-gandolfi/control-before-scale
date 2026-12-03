"""IN3 identity and forwards (Design 2A.4): one work item per message, collisions on the review list, forwards
linked only above the minimum quote length."""

import hashlib

from mails import raw

from emh.domain.enums import IdentityKind
from emh.inbound import identity, mime
from emh.inbound.identity import IdentityRegistry, KnownDeliveries
from emh.inbound.mime import Caps

CAPS = Caps(157_286_400, 100)


def fp(data: bytes) -> str:
    return identity.fingerprint(mime.parse(data, CAPS, hash_attachments=True))


def h(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def test_message_ids_are_normalized_without_nfkc() -> None:
    n = identity.normalize_message_id
    assert n(" <Abc.Def@Kelmora.EXAMPLE.net> ") == "<Abc.Def@kelmora.example.net>"
    assert n("Abc@kelmora.example.net") == "<Abc@kelmora.example.net>"
    assert n("<ｆｕｌｌ@kelmora.example.net>") == "<ｆｕｌｌ@kelmora.example.net>"  # no NFKC on identity
    assert n(None) is None and n("<no-at-sign>") is None and n("<@kelmora.example.net>") is None and n("<x@>") is None


def test_the_fingerprint_ignores_transport_headers_and_sees_content() -> None:
    a = raw(received="from relay1.example.com by mx.kinward-model.example.org")
    b = raw(received="from relay2.example.com by mx2.kinward-model.example.org")
    assert fp(a) == fp(b)  # V1 risk: MIME equality
    assert fp(raw(text="other text")) != fp(a)
    assert fp(raw(attachments=[("a.pdf", "application/pdf", b"1")])) != fp(raw(attachments=[("a.pdf", "application/pdf", b"2")]))
    assert fp(raw(subject="Status  S900000010")) == fp(raw(subject="Status S900000010"))
    unhashed = mime.parse(raw(attachments=[("a.pdf", "application/pdf", b"1")]), CAPS)
    assert identity.fingerprint(unhashed) != fp(raw(attachments=[("a.pdf", "application/pdf", b"1")]))


def test_an_unreadable_date_is_kept_as_text() -> None:
    assert identity._date("not a date") == "not a date"
    assert identity._date("Mon, 30 Nov 2026 14:01:00 -0600") == "2026-11-30T14:01:00-06:00"
    assert identity._date("Mon, 30 Nov 2026 14:01:00 -0000") == "Mon, 30 Nov 2026 14:01:00 -0000"


def test_five_mailboxes_give_one_work_item_with_five_deliveries() -> None:
    reg = IdentityRegistry()
    f = fp(raw())
    regs = [
        reg.register("<m-0001@kelmora.example.net>", f, f"BOX-{i}", h(f"id{i}"), "2026-11-30T14:01:12-06:00") for i in range(5)
    ]
    assert regs[0].new_item and not any(r.new_item for r in regs[1:])
    assert len({r.entry.workitem_id for r in regs}) == 1 and len(regs[0].entry.deliveries) == 5
    again = reg.register("<m-0001@kelmora.example.net>", f, "BOX-0", h("id0"), "2026-11-30T14:01:12-06:00")
    assert not again.new_item and not again.new_delivery and len(again.entry.deliveries) == 5
    assert regs[0].entry.kind is IdentityKind.INTERNET_MESSAGE_ID


def test_work_item_ids_are_stable_across_replays() -> None:
    f = fp(raw())
    a = IdentityRegistry().register("<m-0001@kelmora.example.net>", f, "BOX", h("1"), "t")
    b = IdentityRegistry().register("<M-0001@KELMORA.example.net>".replace("M-", "m-"), f, "BOX", h("1"), "t")
    assert a.entry.workitem_id == b.entry.workitem_id


def test_a_missing_message_id_falls_back_to_the_fingerprint() -> None:
    reg = IdentityRegistry()
    f = fp(raw(message_id=None))
    r = reg.register(None, f, "BOX", h("1"), "t")
    assert r.entry.kind is IdentityKind.FINGERPRINT and r.entry.value_hash == f
    assert not reg.register(None, f, "BOX-2", h("2"), "t").new_item


def test_a_collision_is_two_rows_with_one_collision_id_never_a_merge() -> None:
    reg = IdentityRegistry()
    first = reg.register("<m-0001@kelmora.example.net>", fp(raw()), "BOX", h("1"), "t")
    second = reg.register("<m-0001@kelmora.example.net>", fp(raw(text="different body")), "BOX", h("2"), "t")
    assert second.new_item and second.collision_with == (first.entry.workitem_id,)
    assert first.entry.collision_id == second.entry.collision_id is not None
    assert first.entry.workitem_id != second.entry.workitem_id
    third = reg.register("<m-0001@kelmora.example.net>", fp(raw(text="a third body")), "BOX", h("3"), "t")
    assert third.entry.collision_id == first.entry.collision_id and len(third.collision_with) == 2


def test_a_forward_links_only_above_the_minimum_quote_with_matching_attachments() -> None:
    known = KnownDeliveries()
    original = "Please find the commercial invoice for S900000010 attached. " * 4
    known.add("wi-1", original, ["a" * 64])
    quoted = "\n".join("> " + line for line in original.upper().splitlines())
    assert known.link(quoted, ["a" * 64], 200).workitem_id == "wi-1"
    assert known.link(quoted, ["b" * 64], 200).reason == "no_known_delivery"
    assert known.link(quoted, [], 200).reason == "no_known_delivery"
    assert known.link("> short", ["a" * 64], 200).reason == "quote_too_short"
    assert known.link(quoted, ["a" * 64], 10_000).reason == "quote_too_short"
    assert identity.normalize_quote(">> A\n> b  c") == "a b c"
