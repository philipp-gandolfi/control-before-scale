"""The Function app's settings (C5; Design 5.4 and 5.8): read from the app settings that Bicep writes, checked once.

The package does not read the environment itself (it imports no `os`); `function_app.py` hands it a copy. No secret
lives in the repository: the client-state secret is a Key Vault reference that the host resolves. A setting that is
missing or malformed is named in the error, its value never is.

The mailboxes' directory IDs are deployment data for now; config.v1 revision 7 takes them over (O22).

C5 v3: the SQL store (EMH_SQL_SERVER and EMH_SQL_DATABASE, both or neither), the folder of the receiving configuration
(EMH_RECEIVING_DIR) and the mode (EMH_MODE). Only `report` and `shadow` are accepted: `limited` and `write` need the
writing adapters, which C5 does not have (O18, O19).

C5 v4: EMH_PAGE_WORKER, `true` or `false`, which Bicep writes from the same `pageWorker` as the two functions' Disabled
settings. The delta timer reads the store only when it is `true`: before the store and its users exist, and while the
worker is meant to be off, a database it cannot reach and mailboxes nobody reads are no alarm.

C7: EMH_WRITERS names the effects whose writer passed its tenant test (`docs/tenant-tests.md`); only those are
dispatchable. EMH_STAGES names the `limited` stages switched on (L1 categories, L2 drafts, L3 folders and moves), and
EMH_SCORECARD_DRIVE the library the scorecard's page goes to. `limited` and `write` need at least one writer.
"""

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass

from emh.adapters.sql.azure import DATABASE, SERVER
from emh.domain.enums import Effect, Mode, Stage

MAILBOX = re.compile(r"[A-Z0-9][A-Z0-9-]{1,31}")
GUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
BASE_URL = re.compile(r"https://[a-z0-9][a-z0-9.-]{1,250}[a-z0-9]")
NAMESPACE = re.compile(r"[a-z0-9][a-z0-9-]{4,48}\.servicebus\.windows\.net")
QUEUE = re.compile(r"[a-z0-9][a-z0-9._-]{0,259}")


class SettingsError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class AppSettings:
    tenant: str
    mailboxes: dict[str, str]  # business code -> directory object ID
    frozen: frozenset[str]
    secret: bytes
    base_url: str
    namespace: str
    queue: str
    identity_client_id: str | None
    monitor_connection: str | None
    control: dict[str, str]  # mailboxes outside the pilot, for the deny half of the RBAC probe (T3)
    previous: bytes | None = None  # the client-state secret before a rotation (EM18-17)
    sql_server: str | None = None  # <name>.database.windows.net (C5 v3, O16)
    sql_database: str | None = None
    receiving_dir: str | None = None  # the receiving configuration's folder (emh.app.worker.FILES)
    mode: Mode = Mode.REPORT
    page_worker: bool = False  # EMH_PAGE_WORKER: the page worker is meant to run, so the timer watches it (C5 v4)
    writers: frozenset[Effect] = frozenset()  # EMH_WRITERS: the effects whose writer passed its tenant test (C7)
    stages: frozenset[Stage] = frozenset()  # EMH_STAGES: the `limited` stages switched on (Design 5.10)
    scorecard_drive: str | None = None  # EMH_SCORECARD_DRIVE: the drive ID of the scorecard's library

    @property
    def notification_url(self) -> str:
        """With the secret's generation: eight hex characters of its SHA-256, which tell nothing about the secret."""
        return f"{self.base_url}/api/graph/notify?v={hashlib.sha256(self.secret).hexdigest()[:8]}"

    @property
    def lifecycle_url(self) -> str:
        return f"{self.base_url}/api/graph/lifecycle"


def _need(env: Mapping[str, str], name: str, pattern: re.Pattern[str] | None = None) -> str:
    value = env.get(name, "").strip()
    if not value or (pattern is not None and not pattern.fullmatch(value)):
        raise SettingsError(f"app setting {name} is missing or malformed")
    return value


def _mailboxes(env: Mapping[str, str], name: str, *, required: bool) -> dict[str, str]:
    text = env.get(name, "").strip()
    if not text and not required:
        return {}
    try:
        raw = json.loads(text)
    except ValueError as exc:
        raise SettingsError(f"app setting {name} is missing or malformed") from exc
    if not isinstance(raw, dict) or not raw:
        raise SettingsError(f"app setting {name} is missing or malformed")
    mailboxes: dict[str, str] = {}
    for code, object_id in raw.items():
        if not MAILBOX.fullmatch(str(code)) or not isinstance(object_id, str) or not GUID.fullmatch(object_id):
            raise SettingsError(f"app setting {name} maps business codes to directory object IDs")
        mailboxes[code] = object_id
    if len(set(mailboxes.values())) != len(mailboxes):
        raise SettingsError(f"app setting {name} names one directory object ID twice")
    return mailboxes


def _secret(env: Mapping[str, str], name: str, *, required: bool) -> str:
    """A client-state secret: resolved from Key Vault and at least 32 characters; its value never enters an error."""
    value = _need(env, name) if required else env.get(name, "").strip()
    if not value:
        return ""
    if len(value) < 32 or value.startswith("@Microsoft.KeyVault("):
        raise SettingsError(f"app setting {name} is not resolved or too short")
    return value


def from_env(env: Mapping[str, str]) -> AppSettings:
    tenant = _need(env, "EMH_TENANT_ID", GUID)
    mailboxes = _mailboxes(env, "EMH_MAILBOXES", required=True)
    control = _mailboxes(env, "EMH_CONTROL_MAILBOXES", required=False)
    if set(control) & set(mailboxes) or set(control.values()) & set(mailboxes.values()):
        raise SettingsError("app setting EMH_CONTROL_MAILBOXES names a pilot mailbox")
    frozen = frozenset(c.strip() for c in env.get("EMH_FROZEN", "").split(",") if c.strip())
    if frozen - set(mailboxes):
        raise SettingsError("app setting EMH_FROZEN names a mailbox that EMH_MAILBOXES does not")
    secret = _secret(env, "EMH_CLIENT_STATE_SECRET", required=True)
    previous = _secret(env, "EMH_CLIENT_STATE_SECRET_PREVIOUS", required=False) or None
    if previous == secret:
        raise SettingsError("app setting EMH_CLIENT_STATE_SECRET_PREVIOUS equals the current secret")
    queue = env.get("EMH_WAKE_QUEUE", "").strip() or "wake"
    if not QUEUE.fullmatch(queue):
        raise SettingsError("app setting EMH_WAKE_QUEUE is malformed")
    client_id = env.get("AZURE_CLIENT_ID", "").strip() or None
    if client_id is not None and not GUID.fullmatch(client_id):
        raise SettingsError("app setting AZURE_CLIENT_ID is malformed")
    server, database = env.get("EMH_SQL_SERVER", "").strip() or None, env.get("EMH_SQL_DATABASE", "").strip() or None
    if (server is None) != (database is None):
        raise SettingsError("app settings EMH_SQL_SERVER and EMH_SQL_DATABASE come together")
    if server is not None and not SERVER.fullmatch(server):
        raise SettingsError("app setting EMH_SQL_SERVER is malformed")
    if database is not None and not DATABASE.fullmatch(database):
        raise SettingsError("app setting EMH_SQL_DATABASE is malformed")
    writers = _effects(env.get("EMH_WRITERS", ""))
    stages = _stages(env.get("EMH_STAGES", ""))
    drive = env.get("EMH_SCORECARD_DRIVE", "").strip() or None
    if drive is not None and not DRIVE.fullmatch(drive):
        raise SettingsError("app setting EMH_SCORECARD_DRIVE is malformed")
    if Effect.SCORECARD_PUBLISH in writers and drive is None:
        raise SettingsError("app setting EMH_WRITERS names scorecard.publish without EMH_SCORECARD_DRIVE")
    mode = env.get("EMH_MODE", "").strip() or Mode.REPORT.value
    if mode not in {m.value for m in Mode}:
        raise SettingsError("app setting EMH_MODE is report, shadow, limited or write")
    if mode in (Mode.LIMITED.value, Mode.WRITE.value) and not writers:
        raise SettingsError("app setting EMH_MODE limited and write need a tenant-tested writer in EMH_WRITERS (O18, O19)")
    page_worker = env.get("EMH_PAGE_WORKER", "").strip().lower() or "false"
    if page_worker not in ("true", "false"):
        raise SettingsError("app setting EMH_PAGE_WORKER is true or false")
    return AppSettings(
        tenant=tenant,
        mailboxes=mailboxes,
        frozen=frozen,
        secret=secret.encode("utf-8"),
        previous=None if previous is None else previous.encode("utf-8"),
        base_url=_need(env, "EMH_PUBLIC_URL", BASE_URL),
        namespace=_need(env, "SERVICEBUS__fullyQualifiedNamespace", NAMESPACE),
        queue=queue,
        identity_client_id=client_id,
        monitor_connection=env.get("APPLICATIONINSIGHTS_CONNECTION_STRING", "").strip() or None,
        control=control,
        sql_server=server,
        sql_database=database,
        receiving_dir=env.get("EMH_RECEIVING_DIR", "").strip() or None,
        mode=Mode(mode),
        page_worker=page_worker == "true",
        writers=writers,
        stages=stages,
        scorecard_drive=drive,
    )


WRITABLE = frozenset({
    "category.set", "category.remove", "category.ensure", "folder.ensure", "folder.rename", "folder.move",
    "folder.move.reverse", "draft.create", "scorecard.publish",
})  # fmt: skip  # the effects with a writer in C7 (emh.app.writers)
DRIVE = re.compile(r"^b![A-Za-z0-9_-]{8,200}$")  # a SharePoint drive ID


def _effects(raw: str) -> frozenset[Effect]:
    named = [n.strip() for n in raw.split(",") if n.strip()]
    if set(named) - WRITABLE:
        raise SettingsError("app setting EMH_WRITERS names an effect without a writer")
    return frozenset(Effect(n) for n in named)


def _stages(raw: str) -> frozenset[Stage]:
    named = [n.strip() for n in raw.split(",") if n.strip()]
    if set(named) - {s.value for s in Stage}:
        raise SettingsError("app setting EMH_STAGES names a stage other than L1, L2 and L3")
    return frozenset(Stage(n) for n in named)
