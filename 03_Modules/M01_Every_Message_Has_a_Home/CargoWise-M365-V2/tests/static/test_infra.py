"""C5: the Bicep templates keep the rules of Design 0.4, 0.6 and 5.8 and Engineering Standard 2 and 5.

`bicep build` and `bicep lint` run as gates in tools/tests_run.py; these tests read the text for what a build cannot see:
no key anywhere, Entra ID only, TLS 1.2, the always-ready HTTP group, the switched-off functions, MODEL parameters,
the alert rules against the alarm catalog, and the transformation that keeps Graph's validation token out of the logs."""

import datetime as dt
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
INFRA = ROOT / "infra"
MODULES = {p.stem: p.read_text(encoding="utf-8") for p in sorted((INFRA / "modules").glob("*.bicep"))}
MAIN = (INFRA / "main.bicep").read_text(encoding="utf-8")
FUNCTION_APP = (ROOT / "app" / "function_app.py").read_text(encoding="utf-8")
SETTINGS = (ROOT / "src" / "emh" / "app" / "settings.py").read_text(encoding="utf-8")


def test_the_modules_are_the_ones_design_names() -> None:
    assert set(MODULES) == {
        "functions",
        "identity",
        "keyvault",
        "monitor",
        "servicebus",
        "sql",
        "storage",
        "workspace-transforms",
    }
    assert {p.stem for p in (INFRA / "params").glob("*.bicepparam")} == {"dev", "test", "prod"}


def test_no_key_and_no_secret_anywhere() -> None:
    for name, text in [*MODULES.items(), ("main", MAIN)]:
        assert "listKeys(" not in text and "listSecrets(" not in text, name
        assert "AccountKey" not in text and "SharedAccessKey" not in text, name
        assert "@secure()" not in text, name  # no secret parameter is needed at all


def test_entra_id_only_and_tls_12() -> None:
    assert "allowSharedKeyAccess: false" in MODULES["storage"] and "minimumTlsVersion: 'TLS1_2'" in MODULES["storage"]
    assert "disableLocalAuth: true" in MODULES["servicebus"] and "minimumTlsVersion: '1.2'" in MODULES["servicebus"]
    assert "azureADOnlyAuthentication: true" in MODULES["sql"] and "minimalTlsVersion: '1.2'" in MODULES["sql"]
    assert "enableRbacAuthorization: true" in MODULES["keyvault"] and "enablePurgeProtection: true" in MODULES["keyvault"]
    assert "DisableLocalAuth: true" in MODULES["monitor"]
    assert "minTlsVersion: '1.2'" in MODULES["functions"] and "httpsOnly: true" in MODULES["functions"]
    assert "ftpsState: 'Disabled'" in MODULES["functions"]


def test_the_wake_queue_has_sessions_and_duplicate_detection() -> None:
    sb = MODULES["servicebus"]
    assert "requiresSession: true" in sb and "requiresDuplicateDetection: true" in sb
    assert "name: 'Standard'" in sb


def test_flex_consumption_python_313_and_an_always_ready_http_group() -> None:
    fn = MODULES["functions"]
    assert "name: 'FC1'" in fn and "tier: 'FlexConsumption'" in fn
    assert "name: 'python'" in fn and "version: '3.13'" in fn
    ready = re.search(r"alwaysReady: \[(.*?)\n\s+\]", fn, re.DOTALL)
    assert ready is not None
    # Flex Consumption scales all HTTP functions as one group named `http`; `function:<name>` is for the others (G-F62)
    assert re.findall(r"name: '([^']+)'", ready.group(1)) == ["http"] and "instanceCount: 1" in ready.group(1)
    assert "type: 'UserAssignedIdentity'" in fn


def _span(text: str) -> dt.timedelta:
    hours, minutes, seconds = (int(part) for part in text.split(":"))
    return dt.timedelta(hours=hours, minutes=minutes, seconds=seconds)


def test_a_session_lock_is_renewed_as_long_as_a_function_may_run() -> None:
    """Otherwise a second instance can take a mailbox's session while the first still works on it (G-F68)."""
    host = json.loads((ROOT / "app" / "host.json").read_text(encoding="utf-8"))
    renewal = _span(host["extensions"]["serviceBus"]["maxAutoLockRenewalDuration"])
    assert renewal >= _span(host["functionTimeout"])


def test_the_worker_and_the_sweepers_stay_off_until_a_person_switches_them_on() -> None:
    switched = set(re.findall(r"'AzureWebJobs\.(\w+)\.Disabled': pageWorker \? 'false' : 'true'", MODULES["functions"]))
    assert switched == {"delta_page_worker", "outbox_sweeper", "deadline_sweeper", "scorecard_sweeper"}  # C6 v1
    defined = set(re.findall(r"^def (\w+)\(", FUNCTION_APP, re.MULTILINE))
    assert switched <= defined
    assert "param pageWorker bool = false" in MODULES["functions"] and "param pageWorker bool = false" in MAIN
    assert "EMH_PAGE_WORKER: pageWorker ? 'true' : 'false'" in MODULES["functions"]  # the timer watches what runs
    assert "param mode string = 'report'" in MAIN and "'shadow'" in MAIN  # limited and write need a tested writer (C7):
    assert "param writers string = ''" in MAIN and "EMH_WRITERS: writers" in MODULES["functions"]  # none until a test passes
    assert FUNCTION_APP.count("raise NotWiredError") == 2  # no store, no receiving configuration: the function says so


def test_every_setting_the_app_reads_is_written() -> None:
    read = set(re.findall(r'"((?:EMH|SERVICEBUS|AZURE|APPLICATIONINSIGHTS)_[A-Za-z_]+)"', SETTINGS))
    written = set(re.findall(r"^\s+'?([A-Z][A-Za-z0-9_.]+)'?: ", MODULES["functions"], re.MULTILINE))
    assert read and read <= written, read - written
    assert "@Microsoft.KeyVault(VaultName=" in MODULES["functions"]
    assert "APPLICATIONINSIGHTS_STATSBEAT_DISABLED_ALL: 'true'" in MODULES["functions"]


def test_the_parameter_files_hold_model_values_only() -> None:
    for path in (INFRA / "params").glob("*.bicepparam"):
        text = path.read_text(encoding="utf-8")
        for domain in re.findall(r"@([a-z0-9.-]+)", text):
            assert domain.endswith(".example.org") or domain.endswith(".example.com"), (path.name, domain)
        assert "MODEL" in text


MONITOR_RULES = {
    "outage": "emh-alarm-outage",
    "deadline.silent": "emh-alarm-deadlines-silent",  # C6 v2, while the worker is on (EM22 G-F86)
    "scorecard.silent": "emh-alarm-scorecard-silent",
    "backlog.over_threshold": "emh-alarm-backlog",
    "queue.dead_letter": "emh-wake-dead-letters",
    "sql.storage": "emh-sql-storage",  # the database's own metrics, beside it in sql.bicep (EM20-20)
    "sql.connection_failed": "emh-sql-connection-failed",
    "sql.login_failed": "emh-sql-login-failed",
    "sql.deadlock": "emh-sql-deadlock",
}
SQL_METRICS = {  # rule name -> the Azure SQL Database metric, its aggregation and the catalog code it carries
    "emh-sql-storage": ("storage_percent", "Maximum", "sql.storage"),
    "emh-sql-connection-failed": ("connection_failed", "Total", "sql.connection_failed"),
    "emh-sql-login-failed": ("connection_failed_user_error", "Total", "sql.login_failed"),
    "emh-sql-deadlock": ("deadlock", "Total", "sql.deadlock"),
}


def test_the_alert_rules_cover_the_severities_and_the_monitor_alarms() -> None:
    monitor = MODULES["monitor"]
    levels = re.findall(r"severity: (\d)\n\s+window: '(PT\w+)'\n\s+frequency: '(PT\w+)'\n\s+threshold: (\w+)", monitor)
    # severities 1 and 2 alert on every record; a notice (3) only when it repeats within an hour (G-F63)
    assert levels == [("1", "PT5M", "PT5M", "0"), ("2", "PT5M", "PT5M", "0"), ("3", "PT1H", "PT15M", "noticeThreshold")]
    assert 'Message == "alarm"' in monitor and 'Message == "timer.done"' in monitor
    for message in ("deadlines.done", "scorecard.done"):  # each sweeper's heartbeat, logged by every run
        assert f"message: '{message}'" in monitor and f'"{message}"' in FUNCTION_APP
    assert "[for s in silences: if (pageWorker) {" in monitor and "pageWorker: pageWorker" in MAIN
    assert 'Name == "emh.outbox.held"' in monitor and "DeadletteredMessages" in monitor
    assert '"timer.done"' in FUNCTION_APP
    catalog = yaml.safe_load((ROOT / "src" / "emh" / "obs" / "catalog.yaml").read_text(encoding="utf-8"))["alarms"]
    assert {code for code, entry in catalog.items() if entry.get("source") == "monitor"} == set(MONITOR_RULES)
    sql_rules = MODULES["sql"][MODULES["sql"].index("var metricAlerts = [") : MODULES["sql"].index("resource alerts ")]
    rules = set(re.findall(r"^\s+name: '(emh-[a-z0-9-]+)'", monitor + sql_rules, re.MULTILINE))
    assert rules == set(MONITOR_RULES.values()), rules
    assert "name: 'emh-alarm-severity-${level.severity}'" in monitor
    for rule, (metric, aggregation, code) in SQL_METRICS.items():
        entry = re.search(
            rf"name: '{rule}'\n\s+code: '{re.escape(code)}'\n.*?metric: '(\w+)'\n\s+aggregation: '(\w+)'", MODULES["sql"], re.S
        )
        assert entry is not None and entry.groups() == (metric, aggregation), rule
        assert catalog[code]["severity"] == int(
            re.search(rf"code: '{re.escape(code)}'\n\s+severity: (\d)", MODULES["sql"]).group(1)
        )
    assert "actionGroupId: monitor.outputs.actionGroupId" in MAIN and "output actionGroupId string = oncall.id" in monitor
    assert "metricNamespace: 'Microsoft.Sql/servers/databases'" in MODULES["sql"]


def test_the_database_keeps_backups_for_a_window_kinward_approves() -> None:
    """EM20-30: point-in-time restore for a set window, zone-redundant backup storage, long-term backups by decision."""
    sql = MODULES["sql"]
    assert "backupShortTermRetentionPolicies@" in sql and "retentionDays: backupRetentionDays" in sql
    assert re.search(r"@minValue\(7\)\n@maxValue\(35\)\nparam backupRetentionDays int = 35", sql)
    assert "backupLongTermRetentionPolicies@" in sql and "param longTermWeeklyRetention string = 'PT0S'" in sql
    assert "requestedBackupStorageRedundancy: 'Zone'" in sql
    assert "release workflow applies it" not in sql and "no workflow runs DDL" in sql  # EM20-25


def test_the_validation_token_is_cut_from_stored_requests() -> None:
    """Graph sends `validationToken` in the query; the Functions host records requests past V2's redaction (G-F67)."""
    monitor = MODULES["monitor"]
    assert "kind: 'WorkspaceTransforms'" in monitor
    assert "'Microsoft-Table-AppRequests'" in monitor and "'Microsoft-Table-AppTraces'" in monitor
    assert 'substring(Url, 0, indexof(Url, "?"))' in monitor and monitor.count('contains "validationToken"') == 3
    link = MODULES["workspace-transforms"]
    assert "defaultDataCollectionRuleResourceId: transformsId" in link
    for name in ("sku", "retentionInDays"):  # the second declaration keeps what the first one says
        assert name in link and name in monitor


def test_the_previous_secret_is_read_only_during_a_rotation() -> None:
    fn = MODULES["functions"]
    assert "param clientStatePrevious bool = false" in fn and "SecretName=emh-client-state-previous" in fn
    assert "union({" in fn and "}, previousSecret)" in fn


def test_storage_stays_open_until_networking_exists() -> None:
    """A storage firewall that denies would cut the app off its host storage: no VNet integration yet (EM18-01, O29)."""
    assert re.search(r"@allowed\(\[\s+'Allow'\s+\]\)\nparam storageDefaultAction string = 'Allow'", MAIN)
