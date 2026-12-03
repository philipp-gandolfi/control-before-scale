"""C5: the app settings are checked once, and an error names the setting, never its value."""

import hashlib
import json

import pytest
from app_support import MAILBOX, MAILBOX_ID, OTHER, OTHER_ID, TENANT

from emh.app.settings import SettingsError, from_env

SECRET = "MODEL-client-state-secret-of-forty-characters"  # noqa: S105  # MODEL, not a secret
ENV = {
    "EMH_TENANT_ID": TENANT,
    "EMH_MAILBOXES": json.dumps({MAILBOX: MAILBOX_ID, OTHER: OTHER_ID}),
    "EMH_FROZEN": f" {OTHER} ",
    "EMH_CLIENT_STATE_SECRET": SECRET,
    "EMH_PUBLIC_URL": "https://emh-model.example.com",
    "SERVICEBUS__fullyQualifiedNamespace": "emh-model.servicebus.windows.net",
    "APPLICATIONINSIGHTS_CONNECTION_STRING": "InstrumentationKey=MODEL",
}


def test_good_settings() -> None:
    s = from_env(ENV)
    assert (s.tenant, s.mailboxes, s.frozen, s.queue, s.identity_client_id) == (
        TENANT,
        {MAILBOX: MAILBOX_ID, OTHER: OTHER_ID},
        frozenset({OTHER}),
        "wake",
        None,
    )
    assert (
        s.notification_url
        == "https://emh-model.example.com/api/graph/notify?v=" + hashlib.sha256(SECRET.encode()).hexdigest()[:8]
    )
    assert s.lifecycle_url == "https://emh-model.example.com/api/graph/lifecycle"
    assert (s.secret, s.monitor_connection) == (SECRET.encode(), "InstrumentationKey=MODEL")
    assert from_env(ENV | {"EMH_FROZEN": "", "APPLICATIONINSIGHTS_CONNECTION_STRING": ""}).monitor_connection is None
    assert s.control == {}
    control = {"CONTROL-HOU01": "22222222-2222-4222-8222-222222222222"}
    assert from_env(ENV | {"EMH_CONTROL_MAILBOXES": json.dumps(control)}).control == control


@pytest.mark.parametrize(
    "change",
    [
        {"EMH_TENANT_ID": "Kinward Freight"},
        {"EMH_TENANT_ID": ""},
        {"EMH_MAILBOXES": "not json"},
        {"EMH_MAILBOXES": "[]"},
        {"EMH_MAILBOXES": "{}"},
        {"EMH_MAILBOXES": json.dumps({"clerk@example.com": MAILBOX_ID})},
        {"EMH_MAILBOXES": json.dumps({MAILBOX: "clerk@example.com"})},
        {"EMH_MAILBOXES": json.dumps({MAILBOX: 5})},
        {"EMH_MAILBOXES": json.dumps({MAILBOX: MAILBOX_ID, OTHER: MAILBOX_ID})},
        {"EMH_FROZEN": "UNKNOWN-HOU01"},
        {"EMH_CLIENT_STATE_SECRET": "MODEL-x"},
        {"EMH_CLIENT_STATE_SECRET": "@Microsoft.KeyVault(SecretUri=https://kv-model.vault.azure.net/secrets/x/)"},
        {"EMH_PUBLIC_URL": "http://emh-model.example.com"},
        {"EMH_PUBLIC_URL": "https://emh-model.example.com/path"},
        {"SERVICEBUS__fullyQualifiedNamespace": "emh-model.example.com"},
        {"EMH_WAKE_QUEUE": "Wake Queue"},
        {"AZURE_CLIENT_ID": "not-a-guid"},
        {"EMH_CONTROL_MAILBOXES": json.dumps({MAILBOX: "22222222-2222-4222-8222-222222222222"})},
        {"EMH_CONTROL_MAILBOXES": json.dumps({"CONTROL-HOU01": MAILBOX_ID})},
        {"EMH_CONTROL_MAILBOXES": "[]"},
        {"EMH_CLIENT_STATE_SECRET_PREVIOUS": "MODEL-short"},
        {"EMH_CLIENT_STATE_SECRET_PREVIOUS": "@Microsoft.KeyVault(VaultName=kv-model;SecretName=emh-client-state-previous)"},
        {"EMH_CLIENT_STATE_SECRET_PREVIOUS": SECRET},
    ],
)
def test_a_wrong_setting_is_named_without_its_value(change: dict[str, str]) -> None:
    with pytest.raises(SettingsError) as raised:
        from_env(ENV | change)
    (name,) = change
    assert name in str(raised.value)
    assert all(v not in str(raised.value) for v in change.values() if len(v) > 4)


def test_the_previous_secret_is_optional_and_checked_like_the_current_one() -> None:
    """EM18-17: during a rotation the webhook accepts the secret before it; outside one there is none."""
    assert from_env(ENV).previous is None and from_env(ENV | {"EMH_CLIENT_STATE_SECRET_PREVIOUS": " "}).previous is None
    previous = "MODEL-the-secret-before-the-rotation-of-today"
    assert from_env(ENV | {"EMH_CLIENT_STATE_SECRET_PREVIOUS": previous}).previous == previous.encode()


def test_the_store_the_receiving_folder_and_the_mode_of_c5_v3() -> None:
    plain = from_env(ENV)
    assert (plain.sql_server, plain.sql_database, plain.receiving_dir, plain.mode.value) == (None, None, None, "report")
    sql = {"EMH_SQL_SERVER": "emh-pilot-sql.database.windows.net", "EMH_SQL_DATABASE": "emh"}
    full = from_env(ENV | sql | {"EMH_RECEIVING_DIR": "/home/site/receiving", "EMH_MODE": "shadow", "EMH_PAGE_WORKER": "true"})
    assert (full.sql_server, full.sql_database, full.receiving_dir, full.mode.value, full.page_worker) == (
        "emh-pilot-sql.database.windows.net",
        "emh",
        "/home/site/receiving",
        "shadow",
        True,
    )
    assert not plain.page_worker and not from_env(ENV | {"EMH_PAGE_WORKER": "False"}).page_worker


@pytest.mark.parametrize(
    ("change", "named"),
    [
        ({"EMH_SQL_SERVER": "emh-pilot-sql.database.windows.net"}, "come together"),
        ({"EMH_SQL_DATABASE": "emh"}, "come together"),
        ({"EMH_SQL_SERVER": "collector.example.com", "EMH_SQL_DATABASE": "emh"}, "EMH_SQL_SERVER is malformed"),
        ({"EMH_SQL_SERVER": "emh-pilot-sql.database.windows.net", "EMH_SQL_DATABASE": "emh;x=1"}, "EMH_SQL_DATABASE"),
        ({"EMH_MODE": "write"}, "tenant-tested writer"),
        ({"EMH_MODE": "limited"}, "tenant-tested writer"),
        ({"EMH_MODE": "all"}, "report, shadow, limited or write"),
        ({"EMH_WRITERS": "teams.post"}, "an effect without a writer"),
        ({"EMH_WRITERS": "scorecard.publish"}, "without EMH_SCORECARD_DRIVE"),
        ({"EMH_SCORECARD_DRIVE": "drive-1"}, "EMH_SCORECARD_DRIVE is malformed"),
        ({"EMH_STAGES": "L4"}, "other than L1, L2 and L3"),
        ({"EMH_PAGE_WORKER": "yes"}, "EMH_PAGE_WORKER is true or false"),
    ],
)
def test_a_store_or_mode_setting_that_does_not_fit_is_refused(change: dict[str, str], named: str) -> None:
    with pytest.raises(SettingsError, match=named):
        from_env(ENV | change)
