"""C5: the workflows keep the supply-chain rules of Design 5.8 and Engineering Standard 5.

Actions pinned by commit SHA, no trigger that hands a fork's code a token, the least permissions by default, OIDC only
in the deployment, which a person starts and an environment's reviewers approve, and no secret in the checks."""

import re
from pathlib import Path
from typing import Any

import yaml

from emh.app import worker
from emh.measure import charter

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"
TEXTS = {p.name: p.read_text(encoding="utf-8") for p in sorted(WORKFLOWS.glob("*.yml"))}
DOCS = {name: yaml.safe_load(text) for name, text in TEXTS.items()}
PINNED = re.compile(r"^\s+- uses: [a-z0-9-]+/[a-z0-9-]+@[0-9a-f]{40} # v[0-9]+\.[0-9]+\.[0-9]+$")


def _on(doc: dict[Any, Any]) -> dict[str, Any]:
    triggers = doc.get("on", doc.get(True))  # YAML 1.1 reads a bare `on` as true
    return triggers if isinstance(triggers, dict) else dict.fromkeys(triggers)


def test_the_workflows_of_design_5_2() -> None:
    assert set(TEXTS) == {"ci.yml", "nightly-mutation.yml", "release.yml", "deploy.yml"}


def test_every_action_is_pinned_by_its_commit() -> None:
    for name, text in TEXTS.items():
        uses = [line for line in text.splitlines() if "uses:" in line]
        assert uses, name
        for line in uses:
            assert PINNED.match(line), (name, line)


def test_no_trigger_gives_a_fork_a_token() -> None:
    for name, doc in DOCS.items():
        assert not set(_on(doc)) & {"pull_request_target", "workflow_run", "issue_comment"}, name


def test_permissions_are_read_only_by_default_and_oidc_only_deploys() -> None:
    for name, doc in DOCS.items():
        assert doc["permissions"] == {"contents": "read"}, name
        for job, body in doc["jobs"].items():
            oidc = (body.get("permissions") or {}).get("id-token")
            assert oidc is None or (name == "deploy.yml" and oidc == "write"), (name, job)


def test_the_deployment_is_started_by_a_person_and_approved_per_environment() -> None:
    deploy = DOCS["deploy.yml"]
    assert set(_on(deploy)) == {"workflow_dispatch"}
    assert [body["environment"] for body in deploy["jobs"].values()] == [
        "${{ inputs.environment }}",
        "${{ inputs.environment }}-apply",
    ]
    assert deploy["jobs"]["deploy"]["needs"] == "what-if"
    assert "what-if" in TEXTS["deploy.yml"] and "--result-format FullResourcePayloads" in TEXTS["deploy.yml"]


def test_the_checks_use_no_secret_and_keep_no_credential() -> None:
    for name in ("ci.yml", "nightly-mutation.yml", "release.yml"):
        assert "secrets." not in TEXTS[name], name
    for name, text in TEXTS.items():
        for block in re.findall(r"uses: actions/checkout@[0-9a-f]{40} # v[0-9.]+\n\s+with:\n((?:\s{8,}.+\n)+)", text):
            assert "persist-credentials: false" in block, name
        assert text.count("actions/checkout@") == text.count("persist-credentials: false"), name


def test_downloaded_tools_are_checked_against_their_hashes() -> None:
    for name, text in TEXTS.items():
        downloads = re.findall(r"curl -sSfLo (\S+) https://", text)
        assert len(re.findall(r"sha256sum -c -", text)) >= len(downloads), name
    assert "uv sync --locked" in TEXTS["ci.yml"] and "uv export" not in TEXTS["release.yml"].replace("(uv export --locked", "")


def test_the_release_ships_the_checked_requirements_of_the_app() -> None:
    release = TEXTS["release.yml"]
    check = release.index("tools/supply_chain.py --check lock requirements sbom")
    assert check < release.index("cp app/function_app.py app/host.json app/requirements.txt out/app/")
    assert "cp SBOM.cdx.json" in release and "--python-only" in release
    assert "tools/tests_run.py --python-only" in TEXTS["ci.yml"] and "./gitleaks git --redact" in TEXTS["ci.yml"]


def test_the_release_carries_only_a_receiving_configuration_it_checked() -> None:
    """EM20-09: the seven files of receiving/, checked as the worker loads them, and the digest beside the package;
    since C6 v1 the charter and the catalog too, checked with their own digest."""
    release = TEXTS["release.yml"]
    check = release.index("uv run --locked emh receiving check receiving > out/receiving.check")
    card = release.index("uv run --locked emh scorecard check receiving > out/scorecard.check")
    assert release.index("cp -r src/emh out/app/emh") < check < card < release.index("zip -qrX ../function-app.zip")
    loops = [m.split() for m in re.findall(r"for f in ([a-z. -]+); do", release)]
    assert loops[:2] == [list(worker.FILES), list(charter.FILES)]
    assert "receiving.check scorecard.check > SHA256SUMS" in release
    upload = release[release.index("actions/upload-artifact@") :]
    paths = re.search(r"path: \|\n((?:\s+out/\S+\n)+)", upload)
    assert paths is not None and {"out/receiving.check", "out/scorecard.check", "out/SHA256SUMS"} <= set(paths.group(1).split())
    assert release.index("scorecard.check > SHA256SUMS") < release.index("actions/upload-artifact@")  # EM22 G-F87
