"""Loads the canon: the single source for route, terms, times, promises, access and fixtures."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

CANON_FILES = (
    "case",
    "route",
    "channels",
    "parameters",
    "promises",
    "terms",
    "timeline",
    "access",
    "work_items",
    "labels",
    "messages",
    "cases",
    "gaps",
    "open_points",
    "fixtures",
    "package",
)


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def default_canon_dir() -> Path:
    return project_root() / "canon"


def _fold(text: str) -> str:
    return " ".join(text.replace("_", " ").replace("-", " ").split()).casefold()


class Canon:
    """Read-only view of the canon with the lookups the rules need."""

    def __init__(self, directory: Path | None = None) -> None:
        self.directory = Path(directory) if directory else default_canon_dir()
        self.data: dict[str, Any] = {}
        for name in CANON_FILES:
            with open(self.directory / f"{name}.json", encoding="utf-8") as handle:
                self.data[name] = json.load(handle)

        self.legs: dict[str, dict[str, Any]] = {leg["leg_id"]: leg for leg in self.data["route"]["legs"]}
        self._leg_alias = self._aliases(self.data["terms"]["aliases"]["legs"])
        self._kind_alias = self._aliases(self.data["terms"]["aliases"]["kinds"])
        self._classifier_alias = self._aliases(self.data["terms"]["aliases"]["classifiers"])
        self._equipment_type_alias = self._aliases(self.data["terms"]["aliases"]["equipment_types"])
        self._place_alias = self._aliases(
            {code: place["aliases"] + [place["label"]] for code, place in self.data["case"]["places"].items()}
        )
        self._partner_alias = self._aliases(
            {pid: partner["aliases"] for pid, partner in self.data["case"]["partners"].items()}
        )

    @staticmethod
    def _aliases(table: dict[str, list[str]]) -> dict[str, str]:
        result: dict[str, str] = {}
        for canonical, aliases in table.items():
            for alias in [canonical, *aliases]:
                result[_fold(alias)] = canonical
        return result

    def __getitem__(self, name: str) -> Any:
        return self.data[name]

    # value normalization -------------------------------------------------
    def leg_alias(self, raw: str) -> str:
        return self._leg_alias.get(_fold(raw), raw.strip().casefold())

    def kind_alias(self, raw: str) -> str | None:
        return self._kind_alias.get(_fold(raw))

    def classifier_alias(self, raw: str) -> str | None:
        return self._classifier_alias.get(_fold(raw))

    def equipment_type_alias(self, raw: str) -> str | None:
        return self._equipment_type_alias.get(_fold(raw))

    def place_alias(self, raw: str) -> str:
        return self._place_alias.get(_fold(raw), raw.strip().upper())

    def partner_alias(self, raw: str) -> str:
        return self._partner_alias.get(_fold(raw), raw.strip().upper())

    # route rules ---------------------------------------------------------
    def kinds_for_leg(self, leg_id: str) -> tuple[str, ...]:
        return tuple(event["kind"] for event in self.legs[leg_id]["events"])

    def leg_event(self, leg_id: str, kind: str) -> dict[str, Any]:
        for event in self.legs[leg_id]["events"]:
            if event["kind"] == kind:
                return event
        raise KeyError(f"{kind} is not an event of the {leg_id} leg")

    def expected_place(self, leg_id: str, kind: str, facts: dict[str, Any]) -> str:
        place = self.leg_event(leg_id, kind)["place"]
        if place.startswith("@order."):
            return str(facts[place.split(".", 1)[1]])
        return place

    def releases_before(self, leg_id: str, kind: str) -> list[str]:
        return list(self.legs[leg_id].get("releases_before", {}).get(kind, []))

    def desk_for_leg(self, leg_id: str) -> str:
        return self.legs[leg_id]["desk"]

    def partner_leg(self, partner_id: str) -> str | None:
        partner = self.data["case"]["partners"].get(partner_id)
        return partner["leg"] if partner else None

    # registers -----------------------------------------------------------
    def customer_channel_allowed(self, org_id: str, channel: str) -> bool:
        status = self.data["channels"]["customer_intake"].get(org_id, {}).get(channel)
        return status is not None and status != "OFF"

    def partner_path_allowed(self, leg_id: str, path: str) -> bool:
        status = self.data["channels"]["partner_paths"].get(leg_id, {}).get(path)
        return status is not None and status != "OFF"

    def extractor_authorized(self, extractor: str) -> bool:
        return extractor in self.data["channels"]["authorized_extractors"]

    # access --------------------------------------------------------------
    def can(self, role: str, action: str) -> bool:
        return role in self.data["access"]["decision_rights"].get(action, [])

    def contact(self, contact_id: str) -> dict[str, Any] | None:
        return self.data["access"]["contacts"].get(contact_id)

    def may_view(self, contact_id: str, view: str) -> dict[str, Any] | None:
        contact = self.contact(contact_id)
        if contact and contact["role"] in self.data["access"]["view_roles"][view]:
            return contact
        return None

    def readback_reader_listed(self, reader: str) -> bool:
        return reader in self.data["access"]["readback"]["readers"]

    def shipping_entitlement(self, org_id: str, entitlement: str) -> bool:
        return entitlement in self.data["access"]["readback"]["entitlements"].get(org_id, [])

    # work items, parameters, promises -----------------------------------
    def work_kind(self, kind: str) -> dict[str, Any]:
        return self.data["work_items"]["kinds"][kind]

    def parameter(self, name: str) -> Any:
        return self.data["parameters"][name]["value"]

    def published(self, publication: str) -> bool:
        return publication in self.data["promises"]["pilot_published"]

    def customer_label(self, publication: str) -> str:
        return self.data["terms"]["customer_labels"].get(publication, publication)

    def timeline_event(self, event_id: str) -> dict[str, Any]:
        for event in self.data["timeline"]["events"]:
            if event["id"] == event_id:
                return event
        raise KeyError(event_id)
