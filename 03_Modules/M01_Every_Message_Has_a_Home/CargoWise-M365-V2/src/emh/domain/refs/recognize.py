"""Find reference candidates in one text part.

Two passes over the same text:
1. the raw text with ASCII grammars: exact candidates (`folded = False`)
2. the normalized text (format and unassigned characters removed, NFKC, confusables, upper case): anything found
   only here was folded, including a lower-case job number or container (EM09 G-C08)

A folded candidate is never primary evidence (2A.7). The caller says where the text came from (new part,
subject, quote, signature, ...); splitting a message into those parts belongs to increment C2.
"""

import re
from dataclasses import dataclass, field

from emh.domain.enums import CheckDigit, Location, RefKind
from emh.domain.normalize import ConfusableTable, normalize_for_recognition
from emh.domain.readmodel import ReadModelIndex
from emh.domain.refs import awb, iso6346, labeled
from emh.domain.refs.cw_job import JobNumberFormat
from emh.domain.refs.labeled import LabelSet

# Purchase orders, invoices and bills have no grammar of their own: a token counts only if the read model
# knows it exactly (after separators are removed), or if a label in the text names it.
_GENERIC_TOKEN = re.compile(r"(?<![A-Z0-9])([A-Z0-9][A-Z0-9/-]{2,31})(?![A-Z0-9])")
DICTIONARY_KINDS = (RefKind.PO, RefKind.INVOICE, RefKind.HBL, RefKind.MBL)


@dataclass(frozen=True, slots=True)
class Candidate:
    kind: RefKind
    value_norm: str
    location: Location
    folded: bool
    unassigned: bool
    check_digit: CheckDigit


@dataclass(frozen=True, slots=True)
class Recognizer:
    job_format: JobNumberFormat = field(default_factory=JobNumberFormat)
    labels: LabelSet = field(default_factory=LabelSet)
    confusables: ConfusableTable | None = None
    index: ReadModelIndex | None = None

    def _scan(self, text: str) -> list[tuple[RefKind, str, CheckDigit]]:
        found: list[tuple[RefKind, str, CheckDigit]] = []
        found += [(RefKind.CW_JOB, v, CheckDigit.NOT_APPLICABLE) for v in self.job_format.find(text)]
        found += [(RefKind.CONTAINER, v, iso6346.validate(v)) for v in iso6346.find(text)]
        found += [(RefKind.AWB, v, awb.validate(v)) for v in awb.find(text)]
        found += [(k, v, CheckDigit.NOT_APPLICABLE) for k, v in self.labels.find(text)]
        if self.index is not None:
            for m in _GENERIC_TOKEN.finditer(text.upper()):
                raw = m.group(1)
                found += [
                    (k, labeled.canonical(k, raw), CheckDigit.NOT_APPLICABLE)
                    for k in DICTIONARY_KINDS
                    if self.index.match(k, labeled.canonical(k, raw))
                ]
        return found

    def recognize(self, text: str, location: Location) -> list[Candidate]:
        exact = self._scan(text)
        norm = normalize_for_recognition(text, self.confusables)
        exact_keys = {(k, v) for k, v, _ in exact}
        out: dict[tuple[RefKind, str], Candidate] = {}
        for kind, value, check in exact:
            out.setdefault((kind, value), Candidate(kind, value, location, False, False, check))
        for kind, value, check in self._scan(norm.text.upper()):
            if (kind, value) not in exact_keys:
                out.setdefault((kind, value), Candidate(kind, value, location, True, norm.unassigned, check))
        return list(out.values())
