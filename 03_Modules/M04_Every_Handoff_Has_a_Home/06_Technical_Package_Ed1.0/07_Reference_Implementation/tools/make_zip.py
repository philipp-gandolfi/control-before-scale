"""Build the operational ZIP with two verified checksum levels.

Run with a staged package folder holding the brief PDF and the pro forma PDF.
The program rebuilds the working documents and exports from this reference,
stages an allowlisted source tree and compares two independent ZIP assemblies.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import zipfile
from datetime import datetime
from pathlib import Path

from build_all import ROOT, Canon, generate, release_problems, stale
from build_kit_docs import KIT, REFERENCE, build as build_docs

REFERENCE_DIRS = {"baseline", "canon", "copy", "docs", "exports", "fixtures", "run_sheet", "schemas", "src", "tests", "tools"}
REFERENCE_FILES = {"README.md", "pyproject.toml", "TESTS_RUN.md", "COVERAGE.txt", "RULE_MUTANTS.md"}
KIT_FILES = {
    "00_Start_Here.txt", "02_Technical_Design.md", "02D_Contracts.md",
    "03_Pilot_and_Acceptance.md", "04_Scope_and_Stages.txt",
    "06_Questions_and_H0_Checklist.md", "08_Fact_Sheet.md",
}
WORK_FILES = {
    "route.csv", "channel_register.csv", "work_item_routing.csv", "decision_register.csv",
    "open_points.csv", "h0_cases.csv", "h0_run_sheet.csv", "messages.csv",
}
TEXT_TYPES = {".md", ".json", ".csv", ".py", ".sql", ".toml", ".txt"}
JUNK_DIRS = {"__pycache__", ".pytest_cache", ".hypothesis", ".coverage", "__MACOSX"}
JUNK_FILES = {".coverage", ".DS_Store", "Thumbs.db"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def checksums(files: dict[str, bytes]) -> bytes:
    return "".join(f"{sha(data)}  {name}\n" for name, data in sorted(files.items())).encode("utf-8")


def include_reference() -> dict[str, bytes]:
    result = {name: (ROOT / name).read_bytes() for name in REFERENCE_FILES}
    for directory in REFERENCE_DIRS:
        for path in (ROOT / directory).rglob("*"):
            inside = path.relative_to(ROOT)
            if JUNK_DIRS.intersection(inside.parts) or path.name in JUNK_FILES:
                continue
            if path.is_symlink():
                raise ValueError(f"Unexpected symlink: {inside}")
            if path.is_dir():
                continue
            if path.suffix in {".pyc", ".sqlite", ".db"} or path.name.endswith((".sqlite-wal", ".sqlite-shm")):
                continue
            if path.suffix not in TEXT_TYPES:
                raise ValueError(f"Unexpected reference file: {inside}")
            result[inside.as_posix()] = path.read_bytes()
    return result


def package_files(stage: Path, invoice: str) -> dict[str, bytes]:
    build_docs(stage)
    root_names = {
        "00_Start_Here.txt", "01_Leadership_Brief.pdf", "01_Leadership_Brief_Text.md",
        "02_Developer_Workflow.md", "03_H0_Run_Sheet.md",
        f"05_Pro-Forma-Invoice_Gandolfi-Insight_{invoice}.pdf",
    }
    root_files = {name: (stage / name).read_bytes() for name in root_names}
    kit_files = {name: (stage / KIT / name).read_bytes() for name in KIT_FILES}
    working = {source.name: source.read_bytes() for source in (ROOT / "exports").glob("*.csv")}
    working["h0_run_sheet.csv"] = (ROOT / "run_sheet/h0_run_sheet.csv").read_bytes()
    if set(working) != WORK_FILES:
        raise ValueError(f"Unexpected working file set: {set(working) ^ WORK_FILES}")
    for name, data in working.items():
        root_files[f"04_Working_Files/{name}"] = data
        kit_files[f"05_Working_Files/{name}"] = data
    kit_files.update({f"{REFERENCE}/{name}": data for name, data in include_reference().items()})
    kit_files["SHA256SUMS.txt"] = checksums(kit_files)
    root_files.update({f"{KIT}/{name}": data for name, data in kit_files.items()})
    root_files["SHA256SUMS.txt"] = checksums(root_files)
    return root_files


def assemble(files: dict[str, bytes], top: str, date: str) -> bytes:
    release = datetime.fromisoformat(date + "-01")
    stamp = (release.year, release.month, release.day, 0, 0, 0)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(f"{top}/{name}", date_time=stamp)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--package-root", required=True, type=Path, help="staged operational package")
    args = parser.parse_args()
    canon = Canon()
    current = generate(canon)
    problems = release_problems(canon, current) + stale(current)
    if problems:
        raise SystemExit("Regenerate and resolve: " + ", ".join(problems))
    metadata = canon["package"]
    package_root = args.package_root
    invoice = metadata["pro_forma"]
    first = assemble(package_files(package_root, invoice), args.output.stem, metadata["release_month"])
    second_files = package_files(package_root, invoice)
    second = assemble(second_files, args.output.stem, metadata["release_month"])
    if first != second:
        raise SystemExit("Two package builds differ")
    args.output.write_bytes(first)
    print(f"{args.output.name}: {len(second_files)} files, {len(first)} bytes, SHA-256 {sha(first)}")


if __name__ == "__main__":
    main()
