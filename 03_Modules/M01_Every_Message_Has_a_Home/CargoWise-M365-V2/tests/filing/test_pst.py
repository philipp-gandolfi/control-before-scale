"""PSTs (Design 4.3): the inventory in two steps, stable volume IDs, the import plan and its reconciliation."""

import datetime as dt
import hashlib
from collections.abc import Iterator
from pathlib import Path

import pytest

from emh.adapters.fakes.filing import MODEL_TIME, MemoryFiles, ModelPstLister
from emh.adapters.files.local import LocalFiles
from emh.filing.pst import import_plan, inventory, manifest, reconcile
from emh.filing.pst.import_plan import ITEM_LIMIT_BYTES, Scope, Target
from emh.inbound.identity import normalize_message_id, sha256
from emh.ports.files import FileMeta

ROOTS = {"HOU-FS01-ARCHIVE": "share-a", "HOU-FS02-HOME": "share-b"}
LATER = MODEL_TIME + dt.timedelta(hours=1)
TARGET = Target("OCEAN-IMPORT-HOU01", "ocean-import-hou01@kinward-model.example.org", False, "/Imported/HOU01-2019")
SCOPE = Scope("records_manager", dt.date(2026, 12, 7), "CHG-MODEL-0042")


def files() -> MemoryFiles:
    f = MemoryFiles()
    f.add("share-a", "2019/desk.pst", b"P" * 300)
    f.add("share-a", "notes.txt", b"not a pst")
    f.add("share-b", "john.doe/Archive.PST", b"Q" * 100)
    return f


PERSISTENT = frozenset(ROOTS)  # IT confirmed the file IDs of both MODEL shares as persistent


def test_step_one_reads_metadata_only_and_names_each_volume_once() -> None:
    f = files()
    volumes = inventory.metadata(f, ROOTS, persistent=PERSISTENT)
    assert [(v.root_id, v.relative, v.size, v.identity) for v in volumes] == [
        ("HOU-FS01-ARCHIVE", "2019/desk.pst", 300, "file_id"),
        ("HOU-FS02-HOME", "john.doe/Archive.PST", 100, "file_id"),
    ]
    assert f.reads == 0 and volumes[0].owner == "MODEL\\john.doe"
    f.grow("share-a", "2019/desk.pst", b"P", modified=LATER)
    assert inventory.metadata(f, ROOTS, persistent=PERSISTENT)[0].volume_id == volumes[0].volume_id  # it grew: same volume


def test_without_a_persistent_file_id_the_path_is_the_identity_and_says_so() -> None:
    meta = FileMeta("Desk/Old.pst", 10, MODEL_TIME, None, 7, 0)
    vid, kind = inventory.volume_id("HOU-FS01-ARCHIVE", meta, persistent=True)
    other = FileMeta("desk/old.pst", 99, LATER, None, 8, 0)
    assert kind == "path" and vid == inventory.volume_id("HOU-FS01-ARCHIVE", other, persistent=True)[0]
    assert vid != inventory.volume_id("HOU-FS02-HOME", meta, persistent=True)[0]
    unconfirmed = inventory.metadata(files(), ROOTS)  # no root confirmed: every volume names its path
    assert {v.identity for v in unconfirmed} == {"path"}


def test_g_f53_a_remount_keeps_the_volume_and_two_files_with_one_id_fall_back_to_their_paths() -> None:
    f = files()
    before = inventory.metadata(f, ROOTS, persistent=PERSISTENT)
    f.device = 99  # the share mounted again: another device number on this host
    assert [v.volume_id for v in inventory.metadata(f, ROOTS, persistent=PERSISTENT)] == [v.volume_id for v in before]
    clash = MemoryFiles()
    clash.add("share-a", "a.pst", b"A", file_id=5)
    clash.add("share-a", "b.pst", b"B", file_id=5)  # a mount point inside the share: two volumes, one ID
    found = inventory.metadata(clash, {"R": "share-a"}, persistent={"R"})
    assert [v.identity for v in found] == ["path", "path"] and found[0].volume_id != found[1].volume_id


def test_step_two_hashes_within_its_budget() -> None:
    f = files()
    volumes = inventory.metadata(f, ROOTS)
    digests = inventory.hash_scan(f, ROOTS, volumes, budget_bytes=350, chunk_bytes=64)
    assert [(d.status, d.bytes_read) for d in digests] == [("hashed", 300), ("deferred", 0)]
    assert digests[0].sha256 == hashlib.sha256(b"P" * 300).hexdigest()
    assert inventory.hash_scan(f, ROOTS, volumes, budget_bytes=200)[0].status == "too_large"  # IT raises the budget
    with pytest.raises(ValueError, match="at least one byte"):
        inventory.hash_scan(f, ROOTS, volumes, budget_bytes=0)


def test_g_f52_a_rewrite_that_sets_the_time_back_is_a_change_where_the_platform_says_so() -> None:
    f = files()
    volumes = inventory.metadata(f, ROOTS)
    f.rewrite("share-a", "2019/desk.pst", b"X" * 300)  # same size, the modification time set back
    assert inventory.hash_scan(f, ROOTS, volumes, budget_bytes=10**6)[0].status == "changed"
    f = files()
    volumes = inventory.metadata(f, ROOTS)
    f.on_read[("share-a", "2019/desk.pst")] = lambda: f.rewrite("share-a", "2019/desk.pst", b"Y" * 300)
    digest = inventory.hash_scan(f, ROOTS, volumes, budget_bytes=10**6, chunk_bytes=64)[0]
    assert (digest.status, digest.sha256) == ("changed", None)  # while it was read
    f = files()
    volumes = inventory.metadata(f, ROOTS)
    f.rewrite("share-a", "2019/desk.pst", b"Z" * 300, stamp=False)  # a platform without a change stamp cannot see it
    unseen = inventory.hash_scan(f, ROOTS, volumes, budget_bytes=10**6)[0]
    assert unseen.status == "hashed" and unseen.sha256 == hashlib.sha256(b"Z" * 300).hexdigest()


def test_a_file_that_changes_or_cannot_be_read_gets_no_digest() -> None:
    f = files()
    volumes = inventory.metadata(f, ROOTS)
    f.grow("share-a", "2019/desk.pst", b"P", modified=LATER)
    assert inventory.hash_scan(f, ROOTS, volumes, budget_bytes=10**6)[0].status == "changed"  # since step 1
    f = files()
    volumes = inventory.metadata(f, ROOTS)
    f.on_read[("share-a", "2019/desk.pst")] = lambda: f.grow("share-a", "2019/desk.pst", b"P", modified=LATER)
    assert inventory.hash_scan(f, ROOTS, volumes, budget_bytes=10**6, chunk_bytes=64)[0].status == "changed"  # while read
    f = files()
    volumes = inventory.metadata(f, ROOTS)
    f.locked.add(("share-a", "2019/desk.pst"))
    del f.roots["share-b"]["john.doe/Archive.PST"]
    assert [d.status for d in inventory.hash_scan(f, ROOTS, volumes, budget_bytes=10**6)] == ["unreadable", "missing"]


class Growing(MemoryFiles):
    """A file system whose read hands out more bytes than the stat showed."""

    def chunks(self, root: str, relative: str, size: int) -> Iterator[bytes]:
        yield from super().chunks(root, relative, size)
        yield b"more"


def test_a_read_longer_than_the_file_is_a_change() -> None:
    f = Growing()
    f.add("share-a", "x.pst", b"P" * 10)
    volumes = inventory.metadata(f, {"R": "share-a"})
    assert inventory.hash_scan(f, {"R": "share-a"}, volumes, budget_bytes=100, chunk_bytes=4)[0].status == "changed"


def test_the_local_adapter_only_reads_below_its_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "share"
    (root / "2019").mkdir(parents=True)
    (root / "2019" / "desk.PST").write_bytes(b"P" * 70)
    (root / "readme.txt").write_text("no")
    (tmp_path / "outside.pst").write_bytes(b"O")
    (root / "link.pst").symlink_to(tmp_path / "outside.pst")
    local = LocalFiles()
    (meta,) = list(local.walk(str(root), (".pst",)))
    assert (meta.relative, meta.size) == ("2019/desk.PST", 70) and meta.file_id > 0
    assert b"".join(local.chunks(str(root), "2019/desk.PST", 32)) == b"P" * 70
    assert local.stat(str(root), "../outside.pst") is None and local.stat(str(root), "link.pst") is None
    assert local.stat(str(root), "2019/missing.pst") is None
    with pytest.raises(OSError, match="below the root"):
        list(local.chunks(str(root), "../outside.pst", 32))

    def no_owner(_self: Path) -> str:
        raise NotImplementedError

    monkeypatch.setattr(Path, "owner", no_owner)
    assert local.stat(str(root), "2019/desk.PST") is not None and local.stat(str(root), "2019/desk.PST").owner is None  # type: ignore[union-attr]


def test_the_manifest_hashes_message_ids_like_the_receiving_end() -> None:
    f = files()
    (volume, _b) = inventory.metadata(f, ROOTS)
    lister = ModelPstLister({volume.volume_id: [("/Inbox/", "<A1@Kelmora.EXAMPLE.net>", 10), ("Inbox", None, 5)]})
    m = manifest.listed(lister, volume, "ab" * 32)
    assert m.lister == "MODEL" and m.items[0].folder == "Inbox" and m.items[1].message_id_hash is None
    assert m.items[0].message_id_hash == sha256(normalize_message_id("<A1@Kelmora.EXAMPLE.net>") or "")
    assert list(lister.items(inventory.metadata(f, ROOTS)[1])) == []


def test_the_plan_counts_by_message_id_and_writes_the_mapping_file() -> None:
    rows = [("Inbox", f"<m{i}@example.org>", 10) for i in range(4)] + [("Inbox", "<m0@example.org>", 10)]
    rows += [("Sent", None, 10), ("Sent", "<big@example.org>", ITEM_LIMIT_BYTES + 1), ("Sent", "<m9@example.org>", 10)]
    volume = inventory.Volume("vol-1", "file_id", "R", "a.pst", 6 * 10**9, MODEL_TIME, None)
    m = manifest.manifest(volume, "cd" * 32, rows, lister="MODEL")
    there = [sha256("<m9@example.org>")]
    target = Target("OCEAN-IMPORT-HOU01", "box@kinward-model.example.org", True, "/Imported/2019, desk")
    plan = import_plan.plan(
        m, file_name="a.pst", size=volume.size, target=target, scope=SCOPE, existing=there, planned_on=SCOPE.approved_on
    )
    inbox, sent = plan.expected
    assert (inbox.source, inbox.duplicates, inbox.new) == (5, 1, 4)
    assert (sent.source, sent.already_there, sent.too_large, sent.unidentified, sent.new) == (3, 1, 1, 1, 0)
    assert plan.new_items == 4 and plan.duplicate_hashes == (sha256("<m0@example.org>"),) and len(plan.new_hashes) == 4
    head, row, end = plan.mapping_csv.split("\r\n")
    assert head == import_plan.MAPPING_HEADER and end == ""
    assert row == 'Exchange,,a.pst,box@kinward-model.example.org,TRUE,"/Imported/2019, desk",,,,'
    assert plan.control_file_id == hashlib.sha256(plan.mapping_csv.encode()).hexdigest()
    assert [s.name for s in plan.steps] == [
        "verify_source",
        "dry_run",
        "probe_import",
        "probe_reconcile",
        "import",
        "reconcile",
        "retention_hold_review",
    ]
    assert plan.steps[2].target_folder == f"/EMH-probe/{plan.batch_id}"  # the probe is isolated
    review = plan.steps[-1]
    assert (review.owner, review.due) == ("records_manager", dt.date(2027, 1, 6))
    assert plan.days == pytest.approx(0.25)
    again = import_plan.plan(m, file_name="a.pst", size=1, target=target, scope=SCOPE, planned_on=SCOPE.approved_on)
    assert again.batch_id == plan.batch_id  # the same batch planned twice is the same batch
    other = import_plan.plan(m, file_name="a.pst", size=1, target=TARGET, scope=SCOPE, planned_on=SCOPE.approved_on)
    assert other.batch_id != plan.batch_id
    assert import_plan.schedule([plan, again, other]) == {"OCEAN-IMPORT-HOU01": pytest.approx(0.25 + 2 / (24 * 10**9))}


def test_the_reconciliation_counts_verified_missing_and_unexpected() -> None:
    volume = inventory.Volume("vol-2", "file_id", "R", "b.pst", 100, MODEL_TIME, None)
    m = manifest.manifest(volume, "ef" * 32, [("Inbox", f"<r{i}@example.org>", 10) for i in range(3)], lister="MODEL")
    plan = import_plan.plan(m, file_name="b.pst", size=100, target=TARGET, scope=SCOPE, planned_on=SCOPE.approved_on)
    found = [sha256("<r0@example.org>"), sha256("<r1@example.org>"), sha256("<stray@example.org>")]
    r = reconcile.reconcile(plan, found, before=[sha256("<old@example.org>")])
    assert (r.expected_new, r.verified, r.missing, r.unexpected, r.duplicates, r.complete) == (3, 2, 1, 1, 0, False)
    assert r.manifest_csv.splitlines()[1] == f"{plan.batch_id},Inbox,3,0,0,0,0,3"


def test_g_f54_an_item_without_a_message_id_is_never_counted_as_new() -> None:
    volume = inventory.Volume("vol-3", "file_id", "R", "c.pst", 100, MODEL_TIME, None)
    rows = [("Inbox", f"<c{i}@example.org>", 10) for i in range(12)] + [("Calendar", None, 10)]
    m = manifest.manifest(volume, "ab" * 32, rows, lister="MODEL")
    first = import_plan.plan(m, file_name="c.pst", size=100, target=TARGET, scope=SCOPE, planned_on=SCOPE.approved_on)
    assert (first.new_items, sum(e.unidentified for e in first.expected)) == (12, 1)
    again = import_plan.plan(
        m, file_name="c.pst", size=100, target=TARGET, scope=SCOPE, existing=first.new_hashes, planned_on=SCOPE.approved_on
    )
    assert (again.new_items, sum(e.unidentified for e in again.expected)) == (0, 1)  # the service skips its own reimport


def test_g_f52_the_plan_hashes_the_source_again_before_its_dry_run() -> None:
    f = files()
    (volume, _b) = inventory.metadata(f, ROOTS)
    (digest, _d) = inventory.hash_scan(f, ROOTS, inventory.metadata(f, ROOTS), budget_bytes=10**6)
    m = manifest.manifest(volume, digest.sha256 or "", [], lister="MODEL")
    plan = import_plan.plan(m, file_name="desk.pst", size=volume.size, target=TARGET, scope=SCOPE, planned_on=SCOPE.approved_on)
    assert import_plan.verify(plan, digest)
    f.rewrite("share-a", "2019/desk.pst", b"W" * 300, stamp=False)
    (again, _a) = inventory.hash_scan(f, ROOTS, inventory.metadata(f, ROOTS), budget_bytes=10**6)
    assert not import_plan.verify(plan, again)  # another file: the plan stops before the dry run
    assert not import_plan.verify(plan, inventory.Digest(volume.volume_id, "deferred"))
