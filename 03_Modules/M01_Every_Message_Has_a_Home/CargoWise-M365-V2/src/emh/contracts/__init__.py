"""The published contracts (JSON Schema 2020-12, Appendix D revision 6) and their two-layer check.

`check(name, instance)` runs the schema with an explicit format checker, then the domain validator.

JSON Schema means ECMA-262 patterns and RFC 3339 dates; Python's `re.search` and `fromisoformat` mean something wider
(finding C-04). So every `pattern` is translated before Python runs it: `$` is the very end (`\\Z`), `.` stops at every
line terminator ECMA-262 knows, and constructs whose meaning differs between engines (`\\d`, `\\s`, `\\w`, `\\b`
and their kin, named groups) are refused, so the schemas must spell such classes out. `date` and `date-time` are checked
by `emh.domain.timestamps`, the same functions the pydantic mirror calls.
"""

import datetime as dt
import json
import re
from collections.abc import Iterator, Mapping
from functools import cache
from importlib import resources
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema import validators as js_validators
from jsonschema.exceptions import ValidationError

from emh.domain import timestamps, validators
from emh.domain.errors import DomainError

NAMES = (
    "action.v1",
    "workitem.v1",
    "template.v1",
    "event.v1",
    "readmodel.v1",
    "corpus-message.v1",
    "metrics.v1",
    "scorecard.v1",
    "config.v1",
)
_ECMA_ANY = r"[^\n\r\u2028\u2029]"  # ECMA-262 `.`: anything but a line terminator
_ENGINE_DEPENDENT = frozenset("dDsSwWbBpPkX")
_GROUPS = ("(?:", "(?=", "(?!", "(?<=", "(?<!")


def python_pattern(pattern: str) -> str:
    """The Python form of an ECMA-262 pattern, for `re.search`; refuses what engines read differently (C-04)."""
    out: list[str] = []
    i, in_class = 0, False
    while i < len(pattern):
        c = pattern[i]
        if c == "\\":
            if i + 1 == len(pattern):
                raise ValueError("C-04: a pattern may not end in a backslash")
            if pattern[i + 1] in _ENGINE_DEPENDENT:
                raise ValueError(f"C-04: \\{pattern[i + 1]} differs between engines; spell the class out in {pattern!r}")
            out.append(pattern[i : i + 2])
            i += 2
            continue
        if in_class:
            in_class = c != "]"
            out.append(c)
        elif c == "[":
            in_class = True
            out.append(c)
            if pattern.startswith("^", i + 1):
                out.append("^")
                i += 1
            if pattern.startswith("]", i + 1):
                raise ValueError(f"C-04: a class may not start with ] in {pattern!r}")
        elif c == "$":
            out.append(r"\Z")
        elif c == ".":
            out.append(_ECMA_ANY)
        elif c == "(" and pattern.startswith("(?", i) and not pattern.startswith(_GROUPS, i):
            raise ValueError(f"C-04: only (?: and lookaround groups mean the same everywhere, in {pattern!r}")
        else:
            out.append(c)
        i += 1
    return "".join(out)


@cache
def _compiled(pattern: str) -> re.Pattern[str]:
    return re.compile(python_pattern(pattern))


def _ecma_pattern(
    validator: Any,
    pattern: str,
    instance: Any,
    schema: Mapping[str, Any],  # noqa: ARG001 - jsonschema's keyword signature
) -> Iterator[ValidationError]:
    if validator.is_type(instance, "string") and _compiled(pattern).search(instance) is None:
        yield ValidationError(f"{instance!r} does not match {pattern!r}")


EcmaValidator: Any = js_validators.extend(Draft202012Validator, {"pattern": _ecma_pattern})  # type: ignore[no-untyped-call]


def _date_time(value: object) -> bool:
    if isinstance(value, str):  # the format only: `-00:00` is RFC 3339; its zone comes from the environment (U16)
        timestamps.parse_date_time(value, local_zone=dt.UTC)
    return True


def _date(value: object) -> bool:
    if isinstance(value, str):
        timestamps.parse_date(value)
    return True


def _format_checker() -> FormatChecker:
    """Format assertion switched on explicitly (EM08-98): RFC 3339 date-time with an offset, and date (C-04)."""
    fc = FormatChecker()
    fc.checks("date-time", raises=DomainError)(_date_time)
    fc.checks("date", raises=DomainError)(_date)
    return fc


def format_ok(name: str, value: object) -> bool:
    return _format_checker().conforms(value, name)


@cache
def schema(name: str) -> dict[str, Any]:
    if name not in NAMES:
        raise KeyError(name)
    text = resources.files("emh.contracts").joinpath("schemas", f"{name}.json").read_text(encoding="utf-8")
    loaded: dict[str, Any] = json.loads(text)
    return loaded


@cache
def _validator(name: str) -> Any:
    return EcmaValidator(schema(name), format_checker=_format_checker())


def schema_errors(name: str, instance: Any) -> list[str]:
    errs = sorted(_validator(name).iter_errors(instance), key=lambda e: list(e.absolute_path))
    return [f"/{'/'.join(str(p) for p in e.absolute_path)} {e.validator}" for e in errs]


def domain_errors(name: str, instance: Mapping[str, Any], catalog: Mapping[str, Any] | None = None) -> list[str]:
    if name == "action.v1":
        return validators.action_domain(
            instance["key"], instance["key_hash"], instance["canonical_tuple_b64"], instance["key_label"]
        )
    if name == "workitem.v1":
        return validators.workitem_domain(instance)
    if name == "event.v1":
        return validators.event_domain(instance)
    if name == "template.v1":
        return validators.template_domain(instance)
    if name == "config.v1":
        return validators.config_domain(instance)
    if name == "scorecard.v1":
        if catalog is None:
            return ["scorecard needs its metric catalog"]
        return validators.scorecard_domain(instance, catalog)
    return []


def check(name: str, instance: Any, catalog: Mapping[str, Any] | None = None) -> list[str]:
    """Schema first; the domain validator runs only on an instance with a valid shape."""
    errors = schema_errors(name, instance)
    if errors:
        return errors
    return domain_errors(name, instance, catalog)


def all_patterns() -> list[str]:
    """Every `pattern` of the nine schemas; the schemas use no `patternProperties` (a test checks it)."""
    found: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "pattern" and isinstance(value, str):
                    found.append(value)
                else:
                    walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for name in NAMES:
        walk(schema(name))
    return found
