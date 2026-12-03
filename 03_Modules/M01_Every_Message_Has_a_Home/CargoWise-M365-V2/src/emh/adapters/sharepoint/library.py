"""The controlled-document library, read through Graph (Design 4.1, 5.6; EM03 F02). Not accepted until the tenant
test of C5 (O18): the column names and the approval field are Kinward Freight's to confirm.

The reader sends no request itself. It builds the path and query of two GETs, list items filtered by the
document-control number and the item's versions, and hands them to a JSON getter, `GraphReader.get_json`, which
only reads. Every value that enters a path or a query is checked against its pattern first: the site and list IDs and
the column names when the reader is built, the number on every lookup, the item ID that Graph returns before it is
used (EM16 G-F57). No value can change the path or the query.
"""

import re
from collections.abc import Callable, Mapping
from typing import Any

from emh.ports.docs import LibraryDocument

Getter = Callable[..., Mapping[str, Any]]  # GraphReader.get_json: (path, params, extra=headers) -> JSON object
KEY = re.compile(r"^[A-Z0-9][A-Z0-9-]{1,31}$")
GUID = r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}"
SITE = re.compile(rf"^(?:[a-z0-9](?:[a-z0-9.-]{{0,251}}[a-z0-9])?,{GUID},{GUID}|{GUID})$")  # hostname,site,web or an ID
LIST = re.compile(rf"^{GUID}$")
COLUMN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
ITEM = re.compile(r"^[1-9][0-9]{0,11}$")
PENDING = "2"  # SharePoint's moderation status of an item waiting for approval
NON_INDEXED = {"Prefer": "HonorNonIndexedQueriesWarningMayFailRandomly"}


class LibraryError(Exception):
    """The library's answer is not one document of the expected shape."""


def _major(text: Any) -> int:
    try:
        return int(str(text).split(".", 1)[0])
    except ValueError as exc:
        raise LibraryError("a version that is not a number") from exc


class GraphLibrary:
    def __init__(
        self,
        get: Getter,
        *,
        site_id: str,
        list_id: str,
        key_column: str = "DocumentControlNumber",
        version_column: str = "DocumentVersion",
    ) -> None:
        if not SITE.fullmatch(site_id) or not LIST.fullmatch(list_id):
            raise LibraryError("a site or list ID outside its pattern")
        if not COLUMN.fullmatch(key_column) or not COLUMN.fullmatch(version_column):
            raise LibraryError("a column name outside its pattern")
        self._get, self._site, self._list = get, site_id, list_id
        self._key, self._version = key_column, version_column

    def find(self, key: str) -> LibraryDocument | None:
        if not KEY.fullmatch(key):
            raise LibraryError("a document-control number outside its pattern")
        base = f"/sites/{self._site}/lists/{self._list}/items"
        params = {
            "$filter": f"fields/{self._key} eq '{key}'",
            "$expand": f"fields($select={self._key},{self._version},_ModerationStatus)",
        }
        items = self._get(base, params, extra=NON_INDEXED).get("value")
        if not isinstance(items, list):
            raise LibraryError("a list answer without items")
        if not items:
            return None
        if len(items) > 1:
            raise LibraryError("more than one document with one number")
        item_id = str(items[0].get("id"))
        if not ITEM.fullmatch(item_id):
            raise LibraryError("an item ID that is not a list item's")
        fields = items[0].get("fields") or {}
        found = _major(fields.get(self._version))
        history = self._get(f"{base}/{item_id}/versions", {"$select": "id"}).get("value") or []
        versions = tuple(sorted({_major(v.get("id")) for v in history} | {found}))
        if str(fields.get("_ModerationStatus")) == PENDING:
            published = [v for v in versions if v < found]
            return LibraryDocument(key, published[-1] if published else 0, tuple(published), found)
        return LibraryDocument(key, found, versions, None)
