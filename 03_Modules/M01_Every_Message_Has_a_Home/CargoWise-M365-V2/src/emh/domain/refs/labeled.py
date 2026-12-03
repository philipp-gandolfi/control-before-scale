"""References found only by a label: purchase orders, invoices, house and master bills.

They have no grammar of their own (HBL and MBL until W6), so they only ever corroborate a job number.
Labels are data per language (EN, ES, FR active; DE and PT prepared).
"""

import re
from dataclasses import dataclass, field

from emh.domain.enums import RefKind

DEFAULT_LABELS: dict[RefKind, tuple[str, ...]] = {
    RefKind.PO: ("PO", "P.O.", "PURCHASE ORDER", "ORDEN DE COMPRA", "OC", "BON DE COMMANDE", "BC"),
    RefKind.INVOICE: ("INVOICE", "INV", "FACTURA", "FACTURE"),
    RefKind.HBL: ("HBL", "HOUSE BILL", "HOUSE B/L"),
    RefKind.MBL: ("MBL", "MASTER BILL", "MASTER B/L"),
}
_REF_PATTERN = r"([A-Z0-9][A-Z0-9/-]{2,31})"
_BILL_KINDS = (RefKind.HBL, RefKind.MBL)
_BILL_PREFIX = {RefKind.HBL: "HBL", RefKind.MBL: "MBL"}


@dataclass(frozen=True, slots=True)
class LabelSet:
    labels: dict[RefKind, tuple[str, ...]] = field(default_factory=lambda: dict(DEFAULT_LABELS))

    def find(self, text: str) -> list[tuple[RefKind, str]]:
        upper = text.upper()
        found: list[tuple[RefKind, str]] = []
        for kind, words in self.labels.items():
            alternatives = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
            # The label must end a word: INVALID12345 is not invoice ALID12345, OCEAN12345 is not PO EAN12345.
            # A bill number may follow its label with a hyphen or a slash, HBL-HOU-26-5401; other labels may not
            # (EM09 G-C04, EM11 G-E06).
            separators = "[:#/-]" if kind in _BILL_KINDS else "[:#]"
            rx = re.compile(
                rf"(?<![A-Z0-9])(?:{alternatives})(?![A-Z])(?:\s*(?:NO\.?|NR\.?|N°|#|NUMBER|NUM\.?))?\s*{separators}?\s*{_REF_PATTERN}"
            )
            for m in rx.finditer(upper):
                token = canonical(kind, m.group(1))
                if any(ch.isdigit() for ch in token):
                    found.append((kind, token))
        return found


def normalize(token: str) -> str:
    """Upper case, separators removed: `PO 45-001/A` and `PO45001A` are the same order."""
    return re.sub(r"[/\s-]", "", token.upper())


def canonical(kind: RefKind, token: str) -> str:
    """The form both sides compare: a house or master bill without its own label, so `HBL HOU-26-5401`,
    `HBL-HOU-26-5401` and a CargoWise value `HBL-HOU-26-5401` or `HOU-26-5401` are one bill (EM11 G-E06).
    Applied the same way to the read model and to the text; other kinds are only normalized."""
    value = normalize(token)
    prefix = _BILL_PREFIX.get(kind)
    if prefix and value.startswith(prefix) and len(value) - len(prefix) >= 3:
        rest = value[len(prefix) :]
        if any(ch.isdigit() for ch in rest):
            return rest
    return value
