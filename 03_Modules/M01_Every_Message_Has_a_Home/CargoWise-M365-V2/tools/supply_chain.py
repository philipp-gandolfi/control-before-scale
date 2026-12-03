"""The supply-chain gates of Engineering Standard 3 and 5 (C5, O4): the lock, the Function app's requirements, the SBOM,
pip-audit, bandit, check-jsonschema and the RFC 2606 domain scan.

    python3 -I tools/supply_chain.py --check            every check; exit 1 on the first finding of any
    python3 -I tools/supply_chain.py --check NAME ...   the named checks
    python3 -I tools/supply_chain.py --write            regenerate app/requirements.txt and SBOM.cdx.json from uv.lock

The requirements come from `uv export --locked`, so they carry the lock's hashes and pip installs them in hash-checking
mode. The SBOM is CycloneDX, reproducible, of exactly those requirements: what the Function app runs. pip-audit asks
PyPI's advisory data, so that check needs the network; everything else runs offline. uv is found as `EMH_UV` or on PATH.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-I"]
REQUIREMENTS = ROOT / "app" / "requirements.txt"
SBOM = ROOT / "SBOM.cdx.json"
RFC2606 = re.compile(r"(?:^|\.)(?:example\.(?:com|org|net)|example|test|invalid|localhost)$", re.IGNORECASE)
SERVICE_HOSTS = re.compile(
    r"^(?:graph\.microsoft\.com|github\.com|json-schema\.org|servicebus\.azure\.net|[a-z0-9-]+\.vault\.azure\.net"
    r"|management\.azure\.com|www\.unicode\.org)$"
)  # the allowlist: hosts V2 calls, names as a scope, or takes pinned data from (Unicode); never a person's or a firm's
# management.azure.com: Azure Resource Manager, which the runbook calls to refresh Key Vault references (EM18-16)
ADDRESS = re.compile(r"(?<![A-Za-z0-9:/])[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")
HOST = re.compile(r"https?://(?:[^/@\s]*@)?([A-Za-z0-9.-]+)")
SCANNED = (".py", ".md", ".json", ".jsonl", ".yaml", ".yml", ".bicep", ".bicepparam", ".psd1", ".psm1", ".ps1", ".sql",
           ".txt", ".csv", ".toml", ".eml", ".cfg")  # fmt: skip
SKIPPED = {"data/unicode/18.0.0/confusables.txt", "tests/fixtures/confusables_subset.txt", "uv.lock", "SBOM.cdx.json"}


def run(cmd: list[str], *, stdout_only: bool = False) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)  # noqa: S603 - fixed commands
    return p.returncode, (p.stdout if stdout_only else p.stdout + p.stderr).strip()


def uv() -> str:
    found = os.environ.get("EMH_UV") or shutil.which("uv")
    if not found:
        raise SystemExit("uv not found: set EMH_UV or put uv on PATH")
    return found


def exported() -> str:
    code, text = run([uv(), "export", "--locked", "--extra", "functions", "--no-emit-project", "--format", "requirements-txt",
                      "--no-header"], stdout_only=True)  # fmt: skip
    if code != 0:
        raise SystemExit(f"uv export failed: {text[-300:]}")
    return "# The Function app's dependencies, from uv.lock with their hashes (tools/supply_chain.py --write).\n" + text + "\n"


def sbom(requirements: str) -> str:
    with tempfile.TemporaryDirectory(prefix="emh-sbom-") as tmp:
        req = Path(tmp) / "requirements.txt"
        req.write_text(requirements, encoding="utf-8")
        out = Path(tmp) / "sbom.json"
        code, text = run([*PY, "-m", "cyclonedx_py", "requirements", str(req), "--of", "JSON", "--output-reproducible",
                          "--output-file", str(out)])  # fmt: skip
        if code != 0:
            raise SystemExit(f"cyclonedx-py failed: {text[-300:]}")
        return out.read_text(encoding="utf-8")


def check_lock() -> tuple[bool, str]:
    code, text = run([uv(), "lock", "--check"])
    return code == 0, text.splitlines()[-1] if text else "uv.lock is current"


def check_requirements() -> tuple[bool, str]:
    ok = REQUIREMENTS.is_file() and REQUIREMENTS.read_text(encoding="utf-8") == exported()
    lines = REQUIREMENTS.read_text(encoding="utf-8").splitlines() if REQUIREMENTS.is_file() else []
    pins = sum(1 for line in lines if re.match(r"^[A-Za-z0-9_.-]+==", line))
    return ok, f"app/requirements.txt {'matches' if ok else 'differs from'} uv.lock: {pins} pinned packages with hashes"


def check_sbom() -> tuple[bool, str]:
    ok = SBOM.is_file() and SBOM.read_text(encoding="utf-8") == sbom(REQUIREMENTS.read_text(encoding="utf-8"))
    count = SBOM.read_text(encoding="utf-8").count('"bom-ref"') if SBOM.is_file() else 0
    return ok, f"SBOM.cdx.json {'matches' if ok else 'differs from'} the requirements: {count} components"


def _audit(requirements: Path) -> tuple[int, str]:
    return run([*PY, "-m", "pip_audit", "--requirement", str(requirements), "--require-hashes", "--disable-pip",
                "--progress-spinner", "off", "--strict"])  # fmt: skip


def check_audit() -> tuple[bool, str]:
    """Every locked package, the dev tools too, against PyPI's advisories."""
    export = [uv(), "export", "--locked", "--all-extras", "--no-emit-project", "--format", "requirements-txt", "--no-header"]
    code, text = run(export, stdout_only=True)
    if code != 0:
        return False, text[-200:]
    with tempfile.TemporaryDirectory(prefix="emh-audit-") as tmp:
        req = Path(tmp) / "all.txt"
        req.write_text(text + "\n", encoding="utf-8")
        audited, out = _audit(req)
    return audited == 0, out.splitlines()[-1] if out else "No known vulnerabilities found"


def check_bandit() -> tuple[bool, str]:
    code, text = run([*PY, "-m", "bandit", "-r", "src", "app", "-f", "txt"])
    scanned = re.search(r"Total lines of code: ([0-9]+)", text)
    issues = re.findall(r"^>> Issue: .+$", text, flags=re.MULTILINE)
    lines = f"{scanned.group(1) if scanned else '?'} lines"
    return code == 0 and not issues, issues[0] if issues else f"No issues identified in {lines} of src and app"


def check_schemas() -> tuple[bool, str]:
    schemas = ROOT / "src" / "emh" / "contracts" / "schemas"
    templates = sorted(str(p.relative_to(ROOT)) for p in (ROOT / "config/examples/templates").glob("*.yaml"))
    workflows = sorted(str(p.relative_to(ROOT)) for p in (ROOT / ".github/workflows").glob("*.yml"))
    jobs = [
        (["--schemafile", str(schemas / "config.v1.json")], ["config/examples/pilot-hou01.yaml"]),
        (["--schemafile", str(schemas / "template.v1.json")], templates),
        (["--builtin-schema", "vendor.github-workflows"], workflows),
    ]
    checked = 0
    for args, files in jobs:
        code, text = run([*PY, "-m", "check_jsonschema", *args, *files])
        if code != 0:
            return False, text.splitlines()[-1] if text else "check-jsonschema failed"
        checked += len(files)
    return True, f"ok -- validation done: {checked} files"


def domain_findings(paths: Iterable[Path]) -> list[str]:
    """Every address at a domain outside RFC 2606, and every host outside RFC 2606 and V2's service hosts."""
    found = []
    for path in paths:
        rel = str(path.relative_to(ROOT))
        if rel in SKIPPED or path.suffix not in SCANNED:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        found += [f"{rel}: address at {d}" for d in ADDRESS.findall(text) if not RFC2606.search(d)]
        found += [f"{rel}: host {h}" for h in HOST.findall(text) if not RFC2606.search(h) and not SERVICE_HOSTS.match(h.lower())]
    return sorted(set(found))


def shipped() -> list[Path]:
    code, text = run(["git", "ls-files"])
    if code == 0 and text:
        return [ROOT / line for line in text.splitlines() if (ROOT / line).is_file()]
    return [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]


def check_domains() -> tuple[bool, str]:
    files = shipped()
    findings = domain_findings(files)
    return not findings, findings[0] if findings else f"{len(files)} files: every address and host is RFC 2606 or a service of V2"


CHECKS: dict[str, Callable[[], tuple[bool, str]]] = {
    "lock": check_lock,
    "requirements": check_requirements,
    "sbom": check_sbom,
    "pip-audit": check_audit,
    "bandit": check_bandit,
    "check-jsonschema": check_schemas,
    "domains": check_domains,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", nargs="*", choices=sorted(CHECKS), metavar="NAME")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    if args.write:
        requirements = exported()
        REQUIREMENTS.write_text(requirements, encoding="utf-8")
        SBOM.write_text(sbom(requirements), encoding="utf-8")
        print("wrote app/requirements.txt and SBOM.cdx.json")
        return 0
    failed = 0
    for name in args.check or sorted(CHECKS):
        ok, line = CHECKS[name]()
        failed += not ok
        print(f"{name}: {'pass' if ok else 'FAIL'}: {line}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
