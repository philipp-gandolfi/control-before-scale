"""Layer boundaries with import-linter (Engineering Standard 1.1): the contracts of pyproject.toml hold, and the
check is not vacuous: a contract the code breaks is reported as broken."""

from pathlib import Path

import lint_layers  # tools/lint_layers.py

ROOT = Path(__file__).resolve().parents[2]


def test_the_import_contracts_are_kept() -> None:
    assert lint_layers.lint(ROOT / "pyproject.toml")
    assert lint_layers.main() == 0


def test_a_broken_contract_is_reported(tmp_path: Path) -> None:
    config = tmp_path / ".importlinter"
    config.write_text(
        "[importlinter]\nroot_package = emh\ninclude_external_packages = True\n\n"
        "[importlinter:contract:probe]\nname = The domain core may not use pydantic (a probe that must fail)\n"
        "type = forbidden\nsource_modules = emh.domain\nforbidden_modules = pydantic\n",
        encoding="utf-8",
    )
    assert not lint_layers.lint(config)


def test_a_protected_module_imported_from_outside_its_importers_is_reported(tmp_path: Path) -> None:
    """The writer contract is `protected`: an import from anywhere but `emh.app` breaks it, a new module included."""
    config = tmp_path / ".importlinter"
    config.write_text(
        "[importlinter]\nroot_package = emh\n\n"
        "[importlinter:contract:probe]\nname = Only emh.obs may import its metrics (a probe that must fail: emh.app does)\n"
        "type = protected\nprotected_modules = emh.obs.metrics\nallowed_importers = emh.obs\n",
        encoding="utf-8",
    )
    assert not lint_layers.lint(config)
