"""The page worker's parts (C5 v3; Design 2A, 3.4, 5.9): a captured item through the receiving pipeline, with the
pipeline's state in the SQL store and its proposal in the outbox, all in the item's transaction.

- `Configuration`: the files the receiving end reads, from one folder (EMH_RECEIVING_DIR): `receiving.yaml`,
  `config.yaml` (config.v1), `template.yaml` (template.v1), `intent-rules.yaml`, `quote-markers.yaml`, the pinned
  TR39 table `confusables.txt` and, since C6 v1, `filing-matrix.yaml` (filing-matrix.v1, O22). Kinward Freight's own files,
  not the MODEL examples: until they are there, and the CI job `sql-server` and the tenant tests have passed, the
  worker stays switched off (Bicep `pageWorker`). `manifest` gives the SHA-256 of each file and of all seven together
  (`digest`): the configuration owner signs that digest, the change record names it, `emh receiving check` prints it,
  and the worker logs it (`worker.configuration`, EM20-09).
- `build_receiver`: a receiver on the store's state and the read model in force, built again for every item, so nothing
  an item that rolled back did stays in the process (the restart test of the C2 gates).
- `mail_source`: an earlier text of a thread, read again from its mailbox (ADR-019); a message that is gone gives None.
- `Prefetched`: those texts, read before the item's transaction opens and only looked up inside it (EM19 G-F73).
- `item_steps`: what capture calls for one item, in two steps. `prepare` reads, with no transaction open: the item's
  MIME and the earlier texts its thread names. The step it returns runs in the item's transaction: the pipeline, a
  draft proposal as an outbox row in the mode the admission gives, and since C6 v1 the item's filing (IN8, O30). In
  `report` and `shadow` every row stays shadow (Design 5.10). The draft row's payload names the text by its ID; the
  text is written again when a draft is created (O18), never stored. A message gone before its MIME is read is
  capture's to decide (`capture.gone`, G-F75).
- `filer`: IN8 for the delivery just received (C6 v1). The filing context comes from the matrix, the desks (each
  mailbox of config.v1 whose template is the one in force, with the clients of the desk's assignment, W21) and the
  read model; the eDocs target is the branch's CargoWise instance. One copy is filed per capture, the delivery just
  read, because the work item keeps only the hash of the other deliveries' IDs: each mailbox files its own copy when
  it reads it, and a record lists the deliveries of the capture that proposed it. The filing number is the first one
  whose move keys are free or hold the same move (EM16 G-F59), so a second copy in one mailbox takes the next. Moves
  of new mail pass the fail-open gate of their mailbox, which reads the open review items only when the mode is
  `limited` or `write`. A message seen again in the same mailbox is not filed again.
- `readmodel_age`: the age of the snapshot in force, from its control document alone, for the timer (EM20-18).
"""

import datetime as dt
import hashlib
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from emh import contracts
from emh.adapters.sql.state import ReceivingState, WorkItemTable
from emh.adapters.sql.store import SqlEpisodes, SqlFilingJournal, SqlStore
from emh.app.handlers import ReadModelAge
from emh.domain import timestamps, window
from emh.domain.branch_calendar import BranchCalendar
from emh.domain.errors import DomainError
from emh.domain.model import WorkItem
from emh.domain.normalize import ConfusableTable
from emh.domain.rules import RuleSet
from emh.effects import outbox
from emh.effects.outbox import Admission
from emh.filing import propose as filing
from emh.filing.matrix import FilingMatrix
from emh.filing.propose import Context, Desk
from emh.filing.review_folder import FailOpen
from emh.inbound.pipeline import Outcome, Receiver
from emh.inbound.ports import GoneError, Item, MailReader, UnknownSourceError
from emh.inbound.separate import MarkerSet
from emh.inbound.settings import ReceivingSettings
from emh.ports.effects import Alarms
from emh.ports.store import ActionStore

Mail = Callable[[str, str], bytes | None]  # (mailbox code, immutable ID) -> MIME, None when it is out of reach
Filer = Callable[[Outcome, str, str], None]  # (outcome, mailbox code, immutable ID): IN8 in the item's transaction
DRAFT_PAYLOAD = {"text_id": "status.v1"}  # the template's text, by its ID (O18 writes it again)
FILES = (
    "receiving.yaml",
    "config.yaml",
    "template.yaml",
    "intent-rules.yaml",
    "quote-markers.yaml",
    "confusables.txt",
    "filing-matrix.yaml",
)
MAX_FILINGS = 20  # filing numbers tried for one capture; each copy of a message in one mailbox takes one
REVIEW_LIMIT = 1000  # open review items the fail-open gate reads, oldest deadline first


class ConfigurationError(ValueError):
    """A receiving configuration file that is missing or breaks its contract; the error names the file."""


def manifest(folder: Path) -> dict[str, str]:
    """The SHA-256 of each receiving file, and under `*` the SHA-256 of the seven lines `<sha256>  <name>` in FILES
    order: the digest of the whole configuration (EM20-09)."""
    missing = [name for name in FILES if not (folder / name).is_file()]
    if missing:
        raise ConfigurationError(f"the receiving configuration lacks {', '.join(missing)}")
    files = {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in FILES}
    lines = "".join(f"{files[name]}  {name}\n" for name in FILES)
    return files | {"*": hashlib.sha256(lines.encode("ascii")).hexdigest()}


@dataclass(frozen=True, slots=True)
class Configuration:
    settings: ReceivingSettings
    config: Mapping[str, Any]
    template: Mapping[str, Any]
    ruleset: RuleSet
    markers: MarkerSet
    confusables: ConfusableTable
    matrix: FilingMatrix
    digest: str  # `manifest(folder)["*"]`

    @property
    def rule_version(self) -> str:
        """The template in force, as the receiver and the mailboxes of config.v1 name it."""
        return f"{self.template['template']}@{self.template['version']}"

    @classmethod
    def load(cls, folder: Path) -> "Configuration":
        digest = manifest(folder)["*"]
        config = yaml.safe_load((folder / "config.yaml").read_text(encoding="utf-8"))
        template = yaml.safe_load((folder / "template.yaml").read_text(encoding="utf-8"))
        for name, contract, doc in (("config.yaml", "config.v1", config), ("template.yaml", "template.v1", template)):
            if contracts.check(contract, doc):
                raise ConfigurationError(f"{name} breaks {contract}")
        return cls(
            ReceivingSettings.load(folder / "receiving.yaml"),
            config,
            template,
            RuleSet.load(folder / "intent-rules.yaml"),
            MarkerSet.load(folder / "quote-markers.yaml"),
            ConfusableTable.pinned(folder / "confusables.txt"),
            FilingMatrix.load(folder / "filing-matrix.yaml"),
            digest,
        )


def build_receiver(
    conf: Configuration,
    readmodel: Mapping[str, Any],
    state: ReceivingState,
    *,
    mail: Mail,
    clock: Callable[[], dt.datetime],
) -> Receiver:
    return Receiver(
        settings=conf.settings,
        config=conf.config,
        template=conf.template,
        ruleset=conf.ruleset,
        markers=conf.markers,
        readmodel=readmodel,
        confusables=conf.confusables,
        clock=clock,
        mail=mail,
        registry=state.registry,
        known=state.known,
        threads=state.threads,
        items=state.items,
        draft_counts=state.draft_counts,
        requests=state.requests,
    )


def mail_source(reader: MailReader, registry: Mapping[str, str], max_bytes: int) -> Mail:
    """(mailbox code, immutable ID) -> the message's MIME; None when the mailbox is not registered or the message is gone."""

    def read(code: str, immutable_id: str) -> bytes | None:
        mailbox = registry.get(code)
        if mailbox is None:
            return None
        try:
            return reader.mime(mailbox, immutable_id, max_bytes)
        except GoneError:
            return None

    return read


class Prefetched:
    """The earlier texts of one item's thread (EM19 G-F73). Before the item's transaction a text is read through the
    source and kept; once sealed, inside the transaction, a text that was not read before counts as out of reach, so no
    Graph read runs while the transaction holds its locks. Another process may add a thread entry in between: the reply
    then meets it as unknown, the safe side."""

    def __init__(self, source: Mail) -> None:
        self._source = source
        self._texts: dict[tuple[str, str], bytes | None] = {}
        self.sealed = False

    def __call__(self, mailbox: str, immutable_id: str) -> bytes | None:
        key = (mailbox, immutable_id)
        if key not in self._texts:
            if self.sealed:
                return None
            self._texts[key] = self._source(mailbox, immutable_id)
        return self._texts[key]

    def __len__(self) -> int:
        return len(self._texts)


def filing_context(conf: Configuration, readmodel: Mapping[str, Any]) -> Context:
    clients = frozenset(conf.settings.owner.client_assignment)
    desks = {
        str(m["code"]): Desk(conf.template, clients) for m in conf.config["mailboxes"] if m.get("template") == conf.rule_version
    }
    return Context.build(
        conf.matrix,
        desks,
        readmodel,
        edocs_target=f"cargowise:{readmodel['branch']['code']}",
        edocs_write=bool(conf.config["edocs_write"]),
        rule_version=conf.rule_version,
    )


class ReviewItems:
    """The open review items, read from the store each time the fail-open gate looks (only in `limited` and `write`)."""

    def __init__(self, table: WorkItemTable, limit: int = REVIEW_LIMIT) -> None:
        self._table = table
        self._limit = limit

    def __iter__(self) -> Iterator[WorkItem]:
        return iter(self._table.in_review(self._limit))


def filer(
    conf: Configuration,
    readmodel: Mapping[str, Any],
    store: SqlStore,
    *,
    admission: Admission,
    alarms: Alarms,
    clock: Callable[[], dt.datetime],
    max_filings: int = MAX_FILINGS,
) -> Filer:
    ctx = filing_context(conf, readmodel)
    journal = SqlFilingJournal(store)
    gate = FailOpen(alarms, SqlEpisodes(store), enabled=bool(conf.config["review_list"]["fail_open"]))
    review = ReviewItems(WorkItemTable(store))

    def taken(move: filing.Proposal) -> bool:
        stored = store.get(move.row["key_hash"])
        return stored is not None and dict(stored.payload) != move.payload

    def file(outcome: Outcome, code: str, immutable_id: str) -> None:
        at = clock()
        copies = [filing.Copy(code, immutable_id)]
        documents = [filing.Document(kind, digest) for kind, digest in outcome.documents]
        number = 1
        for _ in range(max_filings):
            plan = filing.propose(outcome.workitem, copies, documents, ctx, at=at, filing=number, internal=outcome.internal)
            if not any(taken(m) for m in plan.moves):
                filing.record(plan, store, admission, at=at, journal=journal, gate=gate, items=review)
                return
            number = plan.next_filing
        raise DomainError("filing.number", f"no free filing number in {max_filings} for one copy")

    return file


def item_steps(
    *,
    receiver: Callable[[Mail], Receiver],
    source: Mail,
    reader: MailReader,
    registry: Mapping[str, str],
    store: ActionStore,
    admission: Admission,
    clock: Callable[[], dt.datetime],
    file: Filer | None = None,
    remember: Callable[[str, str], None] | None = None,
) -> Callable[[str, Item], Callable[[], None]]:
    """Capture's `prepare` for the page worker: the Graph reads, then the step for the item's transaction."""

    def prepare(code: str, item: Item) -> Callable[[], None]:
        texts = Prefetched(source)
        r = receiver(texts)
        raw = reader.mime(registry[code], item.immutable_id, r.caps.mime_bytes)  # a GoneError is capture's to decide
        if raw is None:
            raise UnknownSourceError("the reader returned no MIME")
        r.prefetch(raw)
        texts.sealed = True
        received = dt.datetime.fromisoformat(item.received_at)

        def step() -> None:
            outcome = r.receive(raw, code, item.immutable_id, received)
            if remember is not None:  # the copy's locator, for a writer that acts on it later (C7)
                remember(code, item.immutable_id)
            if outcome.draft is not None:
                payload = {**DRAFT_PAYLOAD, "language": outcome.draft.language}
                outbox.record(store, outcome.draft.row, payload, admission, at=clock())
            if file is not None and outcome.delivered:
                file(outcome, code, item.immutable_id)

        return step

    return prepare


def readmodel_age(store: SqlStore, conf: Configuration, environment: str = "production") -> ReadModelAge:
    """The snapshot's export time from its control document, read as the pipeline reads it: a time written with
    `-00:00` is branch time (U16). The export itself is neither read nor checked here; the page worker does that."""
    max_age = dt.timedelta(minutes=int(conf.config["readmodel"]["max_age_minutes"]))
    control = store.snapshot_control(environment)
    if control is None:
        return ReadModelAge(None, max_age)
    zone = window.zone(BranchCalendar.from_contract(conf.config["calendar"]).zone_name)
    return ReadModelAge(timestamps.parse_date_time(str(control["exported_at"]), local_zone=zone), max_age)
