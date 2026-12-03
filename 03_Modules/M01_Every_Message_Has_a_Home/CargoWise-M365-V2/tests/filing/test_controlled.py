"""Controlled documents (EM03 F02): the number in the message, the library read through Graph, a proposal only."""

import json
from typing import Any

import httpx
import pytest
from filing_support import AT

from emh.adapters.fakes.filing import FakeLibrary
from emh.adapters.graph.client import GraphReader
from emh.adapters.sharepoint.library import NON_INDEXED, GraphLibrary, LibraryError
from emh.filing.controlled import ControlledKey, find, propose
from emh.inbound.ports import DeniedError, UnknownSourceError
from emh.ports.docs import LibraryDocument
from emh.ports.journal import EntryKind

WID = "6f1c2d0e-7a52-4c8e-9f1d-3b2a1c0d9e8f"
SITE = "kinward-model.example.org,0f1e2d3c-4b5a-4968-8776-655443322110,1a2b3c4d-5e6f-4a1b-8c2d-3e4f5a6b7c8d"
LIST = "9a8b7c6d-5e4f-4a3b-9c2d-1e0f9a8b7c6d"


def test_the_number_and_version_are_found_in_subject_and_attachment_names() -> None:
    assert find(["Badge procedure YARD-SOP-17 v3 for all docks"]) == [ControlledKey("YARD-SOP-17", 3)]
    assert find(["yard-sop-17 version 3.pdf", "YARD-SOP-17 v3"]) == [ControlledKey("YARD-SOP-17", 3)]
    assert find(["YARD-SOP-17 v3", "GATE-SOP-4 v1"]) == [ControlledKey("YARD-SOP-17", 3), ControlledKey("GATE-SOP-4", 1)]
    assert find(["XYARD-SOP-17v3", "YARD-SOP-17 v31x", "no number here"]) == []


@pytest.mark.parametrize(
    ("doc", "action"),
    [
        (None, "new_document"),
        (LibraryDocument("YARD-SOP-17", 2, (1, 2), None), "new_version"),
        (LibraryDocument("YARD-SOP-17", 3, (1, 2, 3), None), "already_current"),
        (LibraryDocument("YARD-SOP-17", 4, (3, 4), None), "older_than_current"),
        (LibraryDocument("YARD-SOP-17", 2, (1, 2), 3), "already_pending"),
        (LibraryDocument("YARD-SOP-17", 1, (1,), 2), "new_version"),  # newer than the version waiting for approval
    ],
)
def test_document_control_gets_one_proposal(doc: LibraryDocument | None, action: str) -> None:
    library = FakeLibrary({} if doc is None else {"YARD-SOP-17": doc})
    p = propose([ControlledKey("YARD-SOP-17", 3)], library, workitem_id=WID, at=AT)
    assert p is not None and p.action == action and p.approvals == ("document_control",)
    (entry,) = p.journal
    assert (entry.kind, entry.code, entry.data_type) == (EntryKind.APPROVAL, action, "controlled_documents")
    assert entry.ref_hash is not None and len(entry.ref_hash) == 64


def test_two_numbers_are_a_question_and_none_is_nothing() -> None:
    p = propose([ControlledKey("YARD-SOP-17", 3), ControlledKey("YARD-SOP-17", 2)], FakeLibrary(), workitem_id=WID, at=AT)
    assert p is not None and (p.action, p.key, p.journal[0].ref_hash) == ("several_numbers", None, None)
    assert propose([], FakeLibrary(), workitem_id=WID, at=AT) is None


class Answers:
    """What Graph answers per path, and every call it saw."""

    def __init__(self, items: list[dict[str, Any]], versions: list[dict[str, Any]] | None = None) -> None:
        self.items, self.versions, self.calls = items, versions, []

    def __call__(self, path: str, params: dict[str, str] | None = None, *, extra: dict[str, str] | None = None) -> dict[str, Any]:
        self.calls.append((path, params, extra))
        if path.endswith("/versions"):
            return {"value": self.versions} if self.versions is not None else {}
        return {"value": self.items}


def test_the_library_reads_the_item_and_its_versions() -> None:
    answers = Answers(
        [{"id": "17", "fields": {"DocumentVersion": "3.0", "_ModerationStatus": 0}}], [{"id": "3.0"}, {"id": "2.0"}]
    )
    lib = GraphLibrary(answers, site_id=SITE, list_id=LIST)
    assert lib.find("YARD-SOP-17") == LibraryDocument("YARD-SOP-17", 3, (2, 3), None)
    (path, params, extra), (versions, _p, _e) = answers.calls
    assert path == f"/sites/{SITE}/lists/{LIST}/items" and extra == NON_INDEXED
    assert params == {
        "$filter": "fields/DocumentControlNumber eq 'YARD-SOP-17'",
        "$expand": "fields($select=DocumentControlNumber,DocumentVersion,_ModerationStatus)",
    }
    assert versions == f"/sites/{SITE}/lists/{LIST}/items/17/versions"


def test_a_version_waiting_for_approval_is_pending_not_current() -> None:
    pending = Answers(
        [{"id": "17", "fields": {"DocumentVersion": "3.0", "_ModerationStatus": 2}}], [{"id": "2.0"}, {"id": "1.0"}]
    )
    assert GraphLibrary(pending, site_id=SITE, list_id=LIST).find("YARD-SOP-17") == LibraryDocument("YARD-SOP-17", 2, (1, 2), 3)
    first = Answers([{"id": "1", "fields": {"DocumentVersion": "1.0", "_ModerationStatus": "2"}}])
    assert GraphLibrary(first, site_id=SITE, list_id=LIST).find("YARD-SOP-17") == LibraryDocument("YARD-SOP-17", 0, (), 1)


def test_the_library_refuses_what_it_cannot_answer_for() -> None:
    lib = GraphLibrary(Answers([]), site_id=SITE, list_id=LIST)
    assert lib.find("YARD-SOP-17") is None
    with pytest.raises(LibraryError, match="pattern"):
        lib.find("YARD-SOP-17' or 1 eq 1")  # a value never changes the query
    two = GraphLibrary(Answers([{"id": "1"}, {"id": "2"}]), site_id=SITE, list_id=LIST)
    with pytest.raises(LibraryError, match="more than one"):
        two.find("YARD-SOP-17")
    shapeless = GraphLibrary(lambda *_a, **_k: {"value": "x"}, site_id=SITE, list_id=LIST)
    with pytest.raises(LibraryError, match="without items"):
        shapeless.find("YARD-SOP-17")
    odd = GraphLibrary(Answers([{"id": "1", "fields": {"DocumentVersion": "draft"}}]), site_id=SITE, list_id=LIST)
    with pytest.raises(LibraryError, match="not a number"):
        odd.find("YARD-SOP-17")


def test_the_graph_reader_gets_json_and_nothing_else() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/denied"):
            return httpx.Response(403)
        if request.url.path.endswith("/text"):
            return httpx.Response(200, text="not json")
        if request.url.path.endswith("/list"):
            return httpx.Response(200, text=json.dumps([1, 2]))
        return httpx.Response(200, json={"value": []})

    reader = GraphReader(lambda: "MODEL-TOKEN", transport=httpx.MockTransport(handler))
    assert reader.get_json("/sites/s/lists/l/items", {"$filter": "fields/K eq 'A B'"}, extra=NON_INDEXED) == {"value": []}
    assert seen[0].method == "GET" and seen[0].url.query == b"%24filter=fields%2FK%20eq%20%27A%20B%27"
    assert seen[0].headers["Prefer"].startswith('IdType="ImmutableId"') and "HonorNonIndexed" in seen[0].headers["Prefer"]
    assert reader.get_json("/sites/s") == {"value": []} and seen[1].url.query == b""
    with pytest.raises(UnknownSourceError, match="not JSON"):
        reader.get_json("/sites/s/text")
    with pytest.raises(UnknownSourceError, match="not an object"):
        reader.get_json("/sites/s/list")
    with pytest.raises(DeniedError):
        reader.get_json("/sites/s/denied")
    reader.close()


@pytest.mark.parametrize(
    ("site", "list_id", "column"),
    [
        (SITE + "/lists/OTHER/items?$top=1", LIST, "DocumentControlNumber"),
        ("not a site", LIST, "DocumentControlNumber"),
        (SITE, "list-1", "DocumentControlNumber"),
        (SITE, LIST, "x eq 'a"),
    ],
)
def test_g_f57_no_value_can_change_the_path_or_the_query(site: str, list_id: str, column: str) -> None:
    answers = Answers([])
    with pytest.raises(LibraryError, match="pattern"):
        GraphLibrary(answers, site_id=site, list_id=list_id, key_column=column)
    assert answers.calls == []  # refused before any request
    assert GraphLibrary(answers, site_id="0f1e2d3c-4b5a-4968-8776-655443322110", list_id=LIST).find("YARD-SOP-17") is None


def test_g_f57_an_item_id_from_graph_is_checked_before_it_is_used() -> None:
    odd = Answers([{"id": "17/../../drives", "fields": {"DocumentVersion": "1.0"}}])
    with pytest.raises(LibraryError, match="item ID"):
        GraphLibrary(odd, site_id=SITE, list_id=LIST).find("YARD-SOP-17")
    assert len(odd.calls) == 1  # the versions were never asked for
