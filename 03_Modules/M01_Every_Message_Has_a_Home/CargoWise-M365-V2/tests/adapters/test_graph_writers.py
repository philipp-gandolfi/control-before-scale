"""The effect writers (C7) against a MODEL Graph tenant behind `httpx.MockTransport`: each writer behaves as its
lost-response fake, Graph's errors arrive by kind, and the dispatcher's rules hold on a lost response and a throttle."""

import hashlib
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from dispatch_support import Env
from effects_support import FOLDER, MAILBOX, WORKITEM, intended, payload
from graph_write_fake import DRIVE, INBOX, SENT, USER, Tenant

from emh.adapters.graph import writers as w
from emh.domain.enums import Effect
from emh.ports.effects import (
    CallRejectedError,
    CallSupersededError,
    CallThrottledError,
    CallUncertainError,
    EffectTarget,
    ReadKind,
)

COPY = "AAMkAGI-MODEL-copy-1"  # the immutable ID of the work item's copy in the pilot mailbox
NAMES = {"W1": "W1 Waiting 1 day", "W2": "W2 Waiting 2 days"}
REGISTRY = {MAILBOX: USER}
PAGE = "HOU01/2026-W50/branch_manager.html"
LATEST = "HOU01/latest/branch_manager.html"


def CLOCK() -> float:  # noqa: N802 - a clock that never moves: no walk outlives its call
    return 0.0


def locate(code: str, workitem: str) -> str | None:
    return COPY if (code, workitem) == (MAILBOX, WORKITEM) else None


def text(_action: Any, p: Any) -> str:
    return f"MODEL status ({p.get('language', 'en')})"


def action(effect: Effect, **key: str) -> dict[str, Any]:
    row = intended(effect)
    row["key"] = {**row["key"], **key}
    return row


def page(week: str, html: str | None = None) -> dict[str, Any]:
    html = html or f"<p>MODEL {week}</p>"
    return {"path": f"HOU01/{week}/branch_manager.html", "digest": hashlib.sha256(html.encode()).hexdigest(), "week": week,
            "html": html, "latest": LATEST}  # fmt: skip


@pytest.fixture
def t() -> Tenant:
    tenant = Tenant()
    tenant.put_message(COPY, INBOX, ["Personal"])
    tenant.put_message(WORKITEM, INBOX)  # the MODEL message a move takes (effects_support)
    return tenant


def patches(t: Tenant, pattern: str = r".*") -> int:
    return len([1 for m, p in t.writes() if re.fullmatch(pattern, p)])


# --- categories -------------------------------------------------------------------------------------------------------


def test_a_category_is_added_to_the_copy_once_and_read_back(t: Tenant) -> None:
    cat = w.CategoryWriter(t.graph(), REGISTRY, locate, NAMES)
    a = action(Effect.CATEGORY_SET)
    assert cat.read(a, {}).kind is ReadKind.ABSENT
    native = cat.call(a, {})
    assert native == f"{MAILBOX}/{WORKITEM}/W1"
    assert t.messages[COPY]["categories"] == ["Personal", "W1 Waiting 1 day"]
    assert cat.call(a, {}) == native and patches(t) == 1  # set already: no second call
    found = cat.read(a, {})
    assert (found.kind, found.native_id) == (ReadKind.PRESENT, native)
    assert cat.safe_to_repeat and cat.call_timeout_seconds == 10.0


def test_a_category_is_taken_off_and_one_gone_already_is_no_call(t: Tenant) -> None:
    t.messages[COPY]["categories"] = ["W2 Waiting 2 days", "Personal"]
    cat = w.CategoryWriter(t.graph(), REGISTRY, locate, NAMES)
    a = action(Effect.CATEGORY_REMOVE)  # cat:W2
    assert cat.read(a, {}).kind is ReadKind.ABSENT
    cat.call(a, {})
    assert t.messages[COPY]["categories"] == ["Personal"]
    assert cat.read(a, {}).kind is ReadKind.PRESENT
    cat.call(a, {})
    assert patches(t) == 1


def test_a_code_the_template_does_not_name_is_written_as_its_code(t: Tenant) -> None:
    w.CategoryWriter(t.graph(), REGISTRY, locate, {}).call(action(Effect.CATEGORY_SET), {})
    assert t.messages[COPY]["categories"] == ["Personal", "W1"]


def test_without_a_locator_or_a_registered_mailbox_the_writer_refuses_and_reads_nothing(t: Tenant) -> None:
    cat = w.CategoryWriter(t.graph(), REGISTRY, locate, NAMES)
    other = action(Effect.CATEGORY_SET, business_id="workitem:00000000-0000-4000-8000-000000000000|wait:1|cat:W1")
    stranger = action(Effect.CATEGORY_SET, target_instance="HOU01-OCEAN-EXPORT")
    for a, why in ((other, "no locator"), (stranger, "not registered")):
        with pytest.raises(CallRejectedError, match=why):
            cat.call(a, {})
        assert cat.read(a, {}).kind is ReadKind.UNREADABLE
    assert t.writes() == []


def test_a_master_category_is_created_once_and_found_by_name(t: Tenant) -> None:
    m = w.MasterCategoryWriter(t.graph(), REGISTRY)
    a, p = action(Effect.CATEGORY_ENSURE), {"name": "W1 Waiting 1 day", "color": "preset1"}
    assert m.read(a, p).kind is ReadKind.ABSENT
    assert m.call(a, p) == f"{MAILBOX}/master/W1 Waiting 1 day"
    assert m.read(a, p).kind is ReadKind.PRESENT and t.masters == {"W1 Waiting 1 day": "preset1"}
    with pytest.raises(CallRejectedError, match="409"):  # names are unique (F38)
        m.call(a, p)


# --- folders ----------------------------------------------------------------------------------------------------------


def test_a_folder_is_made_with_its_label_and_found_by_it_after_a_person_renamed_it(t: Tenant) -> None:
    f = w.FolderWriter(t.graph(), REGISTRY, CLOCK)
    a, p = action(Effect.FOLDER_ENSURE), {"parent": "inbox", "name": "PO"}
    assert f.read(a, p).kind is ReadKind.ABSENT
    native = f.call(a, p)
    fid = native.rsplit("/", 1)[1]
    assert t.folders[fid] == {"name": "PO", "parent": INBOX, "prop": a["key_label"]}
    t.folders[fid]["name"] = "PO (renamed by a person)"
    found = f.read(a, p)
    assert (found.kind, found.native_id) == (ReadKind.PRESENT, native)
    with pytest.raises(CallRejectedError, match="409"):  # a sibling has the name
        f.call(action(Effect.FOLDER_ENSURE), {"parent": "inbox", "name": "PO (renamed by a person)"})


def test_a_child_folder_goes_under_its_parent_found_by_property_across_pages(t: Tenant) -> None:
    for n in range(3):
        t.put_folder(f"Other {n}")  # a person's folders, without V2's property
    parent = t.put_folder("CUS-KEL", INBOX, "parent-label")
    t.put_folder("Deeper", parent)
    native = w.FolderWriter(t.graph(), REGISTRY, CLOCK).call(
        action(Effect.FOLDER_ENSURE), {"parent": "parent-label", "name": "PO"}
    )
    assert t.folders[native.rsplit("/", 1)[1]]["parent"] == parent
    with pytest.raises(CallRejectedError, match="no single folder"):
        w.FolderWriter(t.graph(), REGISTRY, CLOCK).call(action(Effect.FOLDER_ENSURE), {"parent": "missing-label", "name": "PO"})


def test_two_folders_with_one_label_are_several(t: Tenant) -> None:
    a = action(Effect.FOLDER_ENSURE)
    t.put_folder("A", INBOX, a["key_label"])
    t.put_folder("B", INBOX, a["key_label"])
    assert w.FolderWriter(t.graph(), REGISTRY, CLOCK).read(a, {"parent": "inbox", "name": "A"}).kind is ReadKind.SEVERAL


def test_a_rename_finds_its_folder_by_label_and_reads_its_name(t: Tenant) -> None:
    f = w.FolderWriter(t.graph(), REGISTRY, CLOCK)
    fid = t.put_folder("20 Quotes", INBOX, "area-20")
    a, p = action(Effect.FOLDER_RENAME), {"folder_label": "area-20", "name": "20 Quotes (MODEL)"}
    assert f.read(a, p).kind is ReadKind.ABSENT
    assert f.call(a, p) == f"{MAILBOX}/folder/{fid}" and t.folders[fid]["name"] == "20 Quotes (MODEL)"
    assert f.read(a, p).kind is ReadKind.PRESENT
    t.put_folder("Copy", INBOX, "area-20")
    assert f.read(a, p).kind is ReadKind.SEVERAL
    with pytest.raises(CallRejectedError, match="single folder"):
        f.call(a, p)


# --- moves ------------------------------------------------------------------------------------------------------------


def test_a_move_goes_from_where_the_proposal_saw_the_message_and_only_from_there(t: Tenant) -> None:
    g = t.graph()
    dest = t.put_folder("21 Open", INBOX, FOLDER)
    mv = w.MoveWriter(g, REGISTRY, w.FolderWriter(g, REGISTRY, CLOCK))
    a, p = action(Effect.FOLDER_MOVE), payload(Effect.FOLDER_MOVE)
    assert mv.read(a, p).kind is ReadKind.ABSENT and not mv.absence_is_decisive
    native = mv.call(a, p)
    assert native == f"{MAILBOX}/{WORKITEM}@{FOLDER}" and t.messages[WORKITEM]["folder"] == dest
    assert mv.read(a, p).kind is ReadKind.PRESENT
    assert mv.call(a, p) == native and patches(t, r".*/move") == 1  # there already: done, no call
    t.messages[WORKITEM]["folder"] = SENT  # a person put it elsewhere (EM07 G-M07)
    with pytest.raises(CallSupersededError):
        mv.call(a, p)
    assert mv.read(a, p).kind is ReadKind.UNREADABLE
    t.messages[WORKITEM]["folder"] = dest
    back = mv.call(action(Effect.FOLDER_MOVE_REVERSE), payload(Effect.FOLDER_MOVE_REVERSE))
    assert back == f"{MAILBOX}/{WORKITEM}@inbox" and t.messages[WORKITEM]["folder"] == INBOX


# --- drafts -----------------------------------------------------------------------------------------------------------


def test_a_draft_is_a_reply_to_the_copy_with_its_token_and_is_found_after_it_was_sent(t: Tenant) -> None:
    d = w.DraftWriter(t.graph(), REGISTRY, locate, text)
    a, p = action(Effect.DRAFT_CREATE), {"text_id": "status.v1", "language": "es"}
    assert d.read(a, p).kind is ReadKind.ABSENT
    native = d.call(a, p)
    made = t.messages[native.rsplit("/", 1)[1]]
    assert (made["prop"], made["body"], made["reply_to"]) == (a["key_label"], "MODEL status (es)", COPY)
    made["folder"] = SENT  # a person sent it
    found = d.read(a, p)
    assert (found.kind, found.native_id) == (ReadKind.PRESENT, native)
    d.call(a, p)
    assert d.read(a, p).kind is ReadKind.SEVERAL
    with pytest.raises(CallRejectedError, match="no locator"):
        d.call(action(Effect.DRAFT_CREATE, business_id="workitem:00000000-0000-4000-8000-000000000000|draft:1"), p)


def test_a_token_with_a_quote_is_escaped_in_the_filter(t: Tenant) -> None:
    d = w.DraftWriter(t.graph(), REGISTRY, locate, text)
    a = action(Effect.DRAFT_CREATE) | {"key_label": "draft.create:O'Brien"}
    d.call(a, {})
    assert d.read(a, {}).kind is ReadKind.PRESENT


# --- the scorecard's page -----------------------------------------------------------------------------------------------


def test_the_page_is_marked_and_the_latest_pointer_moves_forward_only(t: Tenant) -> None:
    s = w.ScorecardFileWriter(t.graph(), DRIVE)
    a, w50 = action(Effect.SCORECARD_PUBLISH), page("2026-W50")
    assert s.read(a, w50).kind is ReadKind.ABSENT
    assert s.call(a, w50) == f"{w50['path']}#{w50['digest']}" and s.safe_to_repeat
    assert s.read(a, w50).kind is ReadKind.PRESENT
    assert t.files[LATEST]["content"] == w50["html"] and t.files[LATEST]["title"] == f"emh-digest:{w50['digest']} week:2026-W50"
    s.call(a, page("2026-W49"))  # a week caught up late
    assert t.files[LATEST]["content"] == w50["html"]
    s.call(a, w51 := page("2026-W51"))
    assert t.files[LATEST]["content"] == w51["html"]
    t.files[PAGE]["title"] = ""  # a person cleared the mark
    assert s.read(a, w50).kind is ReadKind.ABSENT


def test_a_refusal_other_than_404_is_no_absent_page(t: Tenant) -> None:
    s = w.ScorecardFileWriter(t.graph(), DRIVE)
    t.files[PAGE] = {"id": "item-1", "title": "", "content": ""}
    t.plan("GET", r".*/root:/.+:", "fail")  # a 503 on the page's lookup: uncertain, never absent
    assert s.read(action(Effect.SCORECARD_PUBLISH), page("2026-W50")).kind is ReadKind.UNREADABLE
    ok, marked, forbidden = httpx.Response(200, json={"id": "item-1"}), httpx.Response(200, json={}), httpx.Response(403, json={})
    pointer = w.ScorecardFileWriter(serving(ok, marked, forbidden), DRIVE)  # the page is written; the pointer's lookup is refused
    with pytest.raises(CallRejectedError, match="403"):
        pointer.call(action(Effect.SCORECARD_PUBLISH), page("2026-W50"))


def test_an_unmarked_pointer_is_replaced_and_a_page_without_one_writes_none(t: Tenant) -> None:
    s = w.ScorecardFileWriter(t.graph(), DRIVE)
    t.files[LATEST] = {"id": "item-person", "title": "", "content": "a person's page"}
    s.call(action(Effect.SCORECARD_PUBLISH), page("2026-W50"))
    assert t.files[LATEST]["content"] == page("2026-W50")["html"]
    s.call(action(Effect.SCORECARD_PUBLISH), page("2026-W52") | {"latest": None})
    assert t.files[LATEST]["content"] == page("2026-W50")["html"]


# --- Graph's errors, by kind ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fault", "error"),
    [("throttle", CallThrottledError), ("fail", CallUncertainError), ("lose", CallUncertainError), ("drop", CallUncertainError)],
)
def test_graph_errors_arrive_by_kind(t: Tenant, fault: str, error: type[Exception]) -> None:
    t.plan("POST", r".*/outlook/masterCategories", fault)
    with pytest.raises(error):
        w.MasterCategoryWriter(t.graph(), REGISTRY).call(action(Effect.CATEGORY_ENSURE), {"name": "W1", "color": "preset1"})
    assert ("W1" in t.masters) is (fault == "lose")  # a lost response was applied; the others were not


def serving(*responses: httpx.Response) -> w.Graph:
    queue = list(responses)
    return w.Graph(lambda: "MODEL-token", transport=httpx.MockTransport(lambda _r: queue.pop(0)))


def test_a_wait_that_is_no_number_is_a_minute_and_a_429_says_how_long() -> None:
    with pytest.raises(CallThrottledError) as caught:
        serving(httpx.Response(429, headers={"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"})).get("/users/x")
    assert caught.value.retry_after_seconds == 60.0
    with pytest.raises(CallThrottledError) as again:
        serving(httpx.Response(429, headers={"Retry-After": "7"})).get("/users/x")
    assert again.value.retry_after_seconds == 7.0


def test_graph_refuses_other_hosts_other_shapes_and_other_errors() -> None:
    with pytest.raises(CallRejectedError, match="only goes to Graph"):
        serving().send("GET", "https://graph.example.com/v1.0/users")
    with pytest.raises(CallRejectedError, match="not an object"):
        serving(httpx.Response(200, json=[1, 2])).get("/users/x")
    with pytest.raises(CallRejectedError, match="400"):
        serving(httpx.Response(400, json={})).get("/users/x")
    off = serving(httpx.Response(200, json={"value": [{"id": "a"}], "@odata.nextLink": "https://graph.example.com/next"}))
    with pytest.raises(CallRejectedError, match="next link"):
        list(off.values("/users/x/outlook/masterCategories"))
    off = serving(httpx.Response(200, json={"value": [], "@odata.nextLink": "https://graph.example.com/next"}))
    assert w.MasterCategoryWriter(off, REGISTRY).read(action(Effect.CATEGORY_ENSURE), {"name": "W1"}).kind is ReadKind.UNREADABLE
    off.close()


# --- the dispatcher's rules on the writers ------------------------------------------------------------------------------


@pytest.fixture
def env(tmp_path: Path) -> Iterator[Env]:
    e = Env(tmp_path)
    yield e
    e.store.close()
    e.world.db.close()


def wired(t: Tenant) -> dict[Effect, EffectTarget]:
    g = t.graph(timeout=5.0)  # the test lease is 30 s: 5 s visibility, three 5 s calls and the skew fit (EM14 G-F18)
    folders = w.FolderWriter(g, REGISTRY, CLOCK)
    return {
        Effect.CATEGORY_SET: w.CategoryWriter(g, REGISTRY, locate, NAMES),
        Effect.FOLDER_ENSURE: folders,
        Effect.FOLDER_MOVE: w.MoveWriter(g, REGISTRY, folders),
        Effect.DRAFT_CREATE: w.DraftWriter(g, REGISTRY, locate, text),
        Effect.SCORECARD_PUBLISH: w.ScorecardFileWriter(g, DRIVE),
    }


@pytest.mark.parametrize(
    ("effect", "method", "pattern"),
    [
        (Effect.CATEGORY_SET, "PATCH", rf".*/messages/{COPY}"),
        (Effect.FOLDER_ENSURE, "POST", r".*/childFolders"),
        (Effect.FOLDER_MOVE, "POST", r".*/move"),
        (Effect.DRAFT_CREATE, "POST", r".*/createReply"),
    ],
)
def test_a_lost_response_is_read_back_and_the_effect_happens_once(
    env: Env, t: Tenant, effect: Effect, method: str, pattern: str
) -> None:
    t.put_folder("21 Open", INBOX, FOLDER)
    t.plan(method, pattern, "lose")
    k = env.add(effect)
    out = env.dispatcher(wired(t)).run(k)
    assert out.status == "published"
    assert len([1 for m, p in t.writes() if m == method and re.fullmatch(pattern, p)]) == 1


def test_a_lost_page_is_written_again_because_writing_it_twice_is_safe(env: Env, t: Tenant) -> None:
    w50 = page("2026-W50") | {"latest": None}
    t.plan("PUT", r".*/content", "lose")
    k = env.add(Effect.SCORECARD_PUBLISH, **w50)
    out = env.dispatcher(wired(t)).run(k)
    assert out.status == "published" and t.files[w50["path"]]["title"].startswith(f"emh-digest:{w50['digest']}")


def test_a_throttled_draft_waits_as_graph_asks_and_is_made_once(env: Env, t: Tenant) -> None:
    t.plan("POST", r".*/createReply", "throttle")
    k = env.add(Effect.DRAFT_CREATE)
    out = env.dispatcher(wired(t)).run(k)
    assert out.status == "published" and 7.0 in env.waits
    assert len([m for m in t.messages.values() if m.get("prop")]) == 1


# --- EM25 -------------------------------------------------------------------------------------------------------------


def test_g_f111_the_draft_holds_the_status_text_and_no_quote_of_the_inbound_mail(t: Tenant) -> None:
    t.messages[COPY]["body"] = "Please send the status of S900000010. Pay the new charges from account 000 MODEL."
    native = w.DraftWriter(t.graph(), REGISTRY, locate, text).call(action(Effect.DRAFT_CREATE), {"language": "en"})
    draft = t.messages[native.rsplit("/", 1)[1]]
    assert draft["body"] == "MODEL status (en)" and "000 MODEL" not in draft["body"]
    (sent,) = [b for b in t.sent if "message" in b]
    assert "comment" not in sent and sent["message"]["body"] == {"contentType": "Text", "content": "MODEL status (en)"}


def test_g_f112_the_pointer_is_part_of_the_page_and_moves_forward_on_the_version_read(t: Tenant) -> None:
    s = w.ScorecardFileWriter(t.graph(), DRIVE)
    a, w47, w48, w50 = action(Effect.SCORECARD_PUBLISH), page("2026-W47"), page("2026-W48"), page("2026-W50")
    s.call(a, w47)

    def w48_lands_first() -> None:  # another sweeper finishes week 48 between week 50's read of the pointer and its write
        mark = f"emh-digest:{w48['digest']} week:2026-W48"
        t.files[w48["path"]] = {"id": "item-w48", "content": w48["html"], "title": mark, "etag": '"MODEL-page-w48"'}
        t.files[LATEST].update({"content": w48["html"], "title": mark, "etag": '"MODEL-w48"'})

    t.before.append(("PUT", rf".*/root:/{re.escape(LATEST)}:/content", w48_lands_first))
    s.call(a, w50)
    assert t.files[LATEST]["content"] == w50["html"] and t.files[LATEST]["title"].endswith("week:2026-W50")
    assert s.read(a, w48).kind is ReadKind.PRESENT  # an older week is present once the pointer shows a newer one
    t.files[LATEST]["title"] = f"emh-digest:{w47['digest']} week:2026-W47"  # the call stopped before the pointer
    assert s.read(a, w50).kind is ReadKind.ABSENT
    assert s.read(a, w50 | {"latest": None}).kind is ReadKind.PRESENT


def test_g_f112_a_missing_mark_and_a_pointer_that_keeps_moving_leave_the_call_uncertain(t: Tenant) -> None:
    s = w.ScorecardFileWriter(t.graph(), DRIVE)
    t.plan("PATCH", r".*/listItem/fields", "404")  # the list item is not there yet
    with pytest.raises(CallUncertainError, match="404 on the mark"):
        s.call(action(Effect.SCORECARD_PUBLISH), page("2026-W50"))
    for _ in range(w.POINTER_TRIES):
        t.plan("PUT", rf".*/root:/{re.escape(LATEST)}:/content", "412")
    with pytest.raises(CallUncertainError, match="kept changing"):
        s.call(action(Effect.SCORECARD_PUBLISH), page("2026-W51"))


def test_g_f113_a_category_a_person_adds_between_read_and_write_stays(t: Tenant) -> None:
    t.messages[COPY]["categories"] = ["Waiting on broker"]
    cat = w.CategoryWriter(t.graph(), REGISTRY, locate, NAMES)

    def person() -> None:
        t.messages[COPY]["categories"].append("Customer called")
        t.touch(t.messages[COPY])

    t.before.append(("PATCH", rf".*/messages/{COPY}", person))
    with pytest.raises(CallUncertainError, match="412"):
        cat.call(action(Effect.CATEGORY_SET), {})
    cat.call(action(Effect.CATEGORY_SET), {})  # the dispatcher calls again after its read
    assert t.messages[COPY]["categories"] == ["Waiting on broker", "Customer called", "W1 Waiting 1 day"]


def test_g_f113_a_lost_update_is_never_written_through_the_dispatcher(env: Env, t: Tenant) -> None:
    t.messages[COPY]["categories"] = ["Waiting on broker"]
    t.before.append(
        (
            "PATCH",
            rf".*/messages/{COPY}",
            lambda: (t.messages[COPY]["categories"].append("Customer called"), t.touch(t.messages[COPY])),
        )
    )
    out = env.dispatcher(wired(t)).run(env.add(Effect.CATEGORY_SET))
    assert out.status == "published" and t.messages[COPY]["categories"][:2] == ["Waiting on broker", "Customer called"]


def test_g_f114_a_folder_tree_too_large_for_one_call_moves_nothing(t: Tenant) -> None:
    for n in range(30):
        t.put_folder(f"Person {n}")
    t.put_folder("21 Open", INBOX, FOLDER)
    ticks = iter(range(0, 10_000, 2))  # every look at the clock is two seconds later: the walk outlives its call
    folders = w.FolderWriter(t.graph(), REGISTRY, lambda: float(next(ticks)))
    mv = w.MoveWriter(t.graph(), REGISTRY, folders)
    with pytest.raises(CallUncertainError, match="timeout"):
        mv.call(action(Effect.FOLDER_MOVE), payload(Effect.FOLDER_MOVE))
    assert patches(t, r".*/move") == 0 and t.messages[WORKITEM]["folder"] == INBOX
    assert mv.read(action(Effect.FOLDER_MOVE), payload(Effect.FOLDER_MOVE)).kind is ReadKind.UNREADABLE


def test_g_f114_a_folder_found_once_is_not_walked_again(t: Tenant) -> None:
    t.put_folder("21 Open", INBOX, FOLDER)
    g = t.graph()
    mv = w.MoveWriter(g, REGISTRY, w.FolderWriter(g, REGISTRY, CLOCK))
    mv.call(action(Effect.FOLDER_MOVE), payload(Effect.FOLDER_MOVE))
    walks = len([1 for m, p in t.log if p.endswith("/childFolders")])
    mv.call(action(Effect.FOLDER_MOVE_REVERSE), payload(Effect.FOLDER_MOVE_REVERSE))
    assert len([1 for m, p in t.log if p.endswith("/childFolders")]) == walks and t.messages[WORKITEM]["folder"] == INBOX


def test_refusals_other_than_the_expected_ones_stay_refusals(t: Tenant) -> None:
    t.plan("PATCH", rf".*/messages/{COPY}", "404")  # the message is gone: no second call helps
    with pytest.raises(CallRejectedError, match="404"):
        w.CategoryWriter(t.graph(), REGISTRY, locate, NAMES).call(action(Effect.CATEGORY_SET), {})
    s = w.ScorecardFileWriter(t.graph(), DRIVE)
    t.plan("PATCH", r".*/listItem/fields", "412")
    with pytest.raises(CallRejectedError, match="412"):
        s.call(action(Effect.SCORECARD_PUBLISH), page("2026-W50"))
    t.plan("PUT", rf".*/root:/{re.escape(LATEST)}:/content", "404")
    with pytest.raises(CallRejectedError, match="404"):
        s.call(action(Effect.SCORECARD_PUBLISH), page("2026-W51"))
