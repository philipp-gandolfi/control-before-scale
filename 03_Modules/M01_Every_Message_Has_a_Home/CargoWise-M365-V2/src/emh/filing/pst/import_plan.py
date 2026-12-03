"""The PST import plan (Design 4.3; EM07 G-M04, EM08-29, EM08-79; EM03 F10). Planned in the pilot, run later by IT.

- **Steps:** the file is hashed again and must match the inventory's digest (EM16 G-F52), then a dry run of the mapping,
  a probe import into an isolated folder, its reconciliation, the import, the reconciliation per target folder, and a
  dated review of the retention hold by a named role. The import service turns the hold on without end; it suspends
  retention processing and is not a legal hold.
- **Throughput:** roughly 24 GB per day per target mailbox, not guaranteed; the files of one mailbox run one after
  another, so the estimate adds up per mailbox.
- **Identity:** the batch ID derives from the volume ID, the target and the approved scope, so the same batch planned
  twice is the same batch. The import service skips what it imported before into the same folder; a different PST
  with the same mail is not caught by it (EM08-79), so the plan counts by Internet-Message-ID across the batch and against
  the target first. An item over the service's size limit is skipped by the service and counted as such. An item
  without a Message-ID (a calendar entry, a contact) cannot be compared: it is counted as unidentified, never as new,
  and the service's own skip of what it imported into the same folder before is what keeps it from a second import
  (EM16 G-F54).
- **The mapping file** is written for the import service; its SHA-256 is the control file ID the reconciliation
  refers to. V2 uploads nothing.
"""

import datetime as dt
import hashlib
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from emh.filing.pst.inventory import Digest
from emh.filing.pst.manifest import Manifest

BATCH_NAMESPACE = uuid.UUID("636554b2-f50f-47ca-b96c-5e18d1ee4f47")  # MODEL namespace for batch IDs
DAILY_BYTES = 24 * 10**9  # roughly, per target mailbox (EM08-29), not guaranteed
ITEM_LIMIT_BYTES = 157_286_400  # the service skips an item over 150 MB, the Exchange Online message limit
MAPPING_HEADER = (
    "Workload,FilePath,Name,Mailbox,IsArchive,TargetRootFolder,ContentCodePage,SPFileContainer,SPManifestContainer,SPSiteUrl"
)
StepName = Literal["verify_source", "dry_run", "probe_import", "probe_reconcile", "import", "reconcile", "retention_hold_review"]


@dataclass(frozen=True, slots=True)
class Target:
    mailbox_code: str
    mailbox: str  # what the import service's mapping names: the target's SMTP address or mailbox GUID
    archive: bool
    root_folder: str  # the folder the import goes under, such as /Imported/HOU01-2019


@dataclass(frozen=True, slots=True)
class Scope:
    approved_by: str  # the role that approved, such as records_manager
    approved_on: dt.date
    reference: str  # the change record of the approval


@dataclass(frozen=True, slots=True)
class Expected:
    folder: str
    source: int
    duplicates: int  # a second item with a Message-ID already in this batch
    already_there: int  # in the target before the import
    too_large: int  # skipped by the service
    unidentified: int  # without a Message-ID: counted by folder only, never as new (EM16 G-F54)
    new: int  # what the import adds of the items with a Message-ID


@dataclass(frozen=True, slots=True)
class Step:
    order: int
    name: StepName
    target_folder: str | None = None
    owner: str | None = None
    due: dt.date | None = None


@dataclass(frozen=True, slots=True)
class ImportPlan:
    batch_id: str
    volume_id: str
    source_sha256: str
    target: Target
    scope: Scope
    expected: tuple[Expected, ...]
    duplicate_hashes: tuple[str, ...]  # documented, never imported twice
    new_hashes: frozenset[str]  # what the target holds after the import, for the reconciliation
    mapping_csv: str
    control_file_id: str
    steps: tuple[Step, ...]
    days: float

    @property
    def new_items(self) -> int:
        return sum(e.new for e in self.expected)


def csv_field(value: str) -> str:
    if any(ch in value for ch in ',"\r\n'):
        return '"' + '""'.join(value.split('"')) + '"'  # a quote doubled, as RFC 4180 has it
    return value


def mapping(file_name: str, target: Target, root_folder: str) -> str:
    """The import service's mapping file for one PST into one target folder."""
    row = ["Exchange", "", file_name, target.mailbox, "TRUE" if target.archive else "FALSE", root_folder, "", "", "", ""]
    return MAPPING_HEADER + "\r\n" + ",".join(csv_field(v) for v in row) + "\r\n"


def plan(
    manifest: Manifest,
    *,
    file_name: str,
    size: int,
    target: Target,
    scope: Scope,
    existing: Iterable[str] = (),
    planned_on: dt.date,
    hold_owner: str = "records_manager",
    hold_review_days: int = 30,
    probe_folder: str = "/EMH-probe",
) -> ImportPlan:
    """The plan for one volume into one target. `existing`: Message-ID hashes the target holds already."""
    there = set(existing)
    batch: set[str] = set()
    duplicates: list[str] = []
    counts: dict[str, list[int]] = {}  # folder: source, duplicates, already, too large, unidentified, new
    for it in manifest.items:
        c = counts.setdefault(it.folder, [0, 0, 0, 0, 0, 0])
        c[0] += 1
        h = it.message_id_hash
        if it.size > ITEM_LIMIT_BYTES:
            c[3] += 1
        elif h is None:
            c[4] += 1
        elif h in batch:
            c[1] += 1
            duplicates.append(h)
        elif h in there:
            c[2] += 1
            batch.add(h)
        else:
            c[5] += 1
            batch.add(h)
    expected = tuple(Expected(f, *counts[f]) for f in sorted(counts))
    batch_id = str(uuid.uuid5(BATCH_NAMESPACE, f"{manifest.volume_id}|{target.mailbox_code}|{target.archive}|{scope.reference}"))
    text = mapping(file_name, target, target.root_folder)
    probe = f"{probe_folder}/{batch_id}"
    steps = (
        Step(1, "verify_source"),  # hash the PST again; a digest other than `source_sha256` stops the plan
        Step(2, "dry_run", target.root_folder),
        Step(3, "probe_import", probe),
        Step(4, "probe_reconcile", probe),
        Step(5, "import", target.root_folder),
        Step(6, "reconcile", target.root_folder),
        Step(7, "retention_hold_review", None, hold_owner, planned_on + dt.timedelta(days=hold_review_days)),
    )
    new_hashes = frozenset(batch - there)
    return ImportPlan(
        batch_id,
        manifest.volume_id,
        manifest.source_sha256,
        target,
        scope,
        expected,
        tuple(sorted(set(duplicates))),
        new_hashes,
        text,
        hashlib.sha256(text.encode("utf-8")).hexdigest(),
        steps,
        size / DAILY_BYTES,
    )


def schedule(plans: Sequence[ImportPlan]) -> dict[str, float]:
    """Days per target mailbox: its files run one after another, at roughly 24 GB per day."""
    out: dict[str, float] = {}
    for p in plans:
        out[p.target.mailbox_code] = out.get(p.target.mailbox_code, 0.0) + p.days
    return out


def verify(plan: ImportPlan, digest: Digest) -> bool:
    """Step 1: the PST hashed again right before the dry run is the file the plan was made for (EM16 G-F52)."""
    return digest.volume_id == plan.volume_id and digest.status == "hashed" and digest.sha256 == plan.source_sha256
