"""The reconciliation of a probe or an import (Design 4.3; EM03 F10): the target against the plan, by Message-ID.

The target listing comes from a read of the target folder (Message-ID hashes only). Items the plan expected and
found are verified; expected and absent are missing; found in the target but neither planned nor there before are
unexpected. Duplicates are documented, never imported twice. The manifest lists counts per folder and the
duplicates' hashes, never an ID in clear. An item without a Message-ID is counted by folder, not by hash.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from emh.filing.pst.import_plan import ImportPlan, csv_field


@dataclass(frozen=True, slots=True)
class Reconciliation:
    batch_id: str
    expected_new: int
    verified: int
    missing: int
    unexpected: int
    duplicates: int
    unidentified: int  # expected without a Message-ID: to be counted in the target folder by a person
    manifest_csv: str

    @property
    def complete(self) -> bool:
        return self.missing == 0 and self.unexpected == 0


def reconcile(plan: ImportPlan, after: Iterable[str], *, before: Iterable[str] = ()) -> Reconciliation:
    """`after`: the Message-ID hashes in the target now; `before`: those it held when the plan was made."""
    now, earlier = set(after), set(before)
    verified = len(plan.new_hashes & now)
    missing = len(plan.new_hashes - now)
    unexpected = len(now - plan.new_hashes - earlier)
    lines = ["batch_id,folder,source,duplicates,already_there,too_large,unidentified,new"]
    lines += [
        f"{plan.batch_id},{csv_field(e.folder)},{e.source},{e.duplicates},{e.already_there},{e.too_large},{e.unidentified},{e.new}"
        for e in plan.expected
    ]
    lines += [f"{plan.batch_id},duplicate,{h},,,,," for h in plan.duplicate_hashes]
    return Reconciliation(
        plan.batch_id,
        len(plan.new_hashes),
        verified,
        missing,
        unexpected,
        len(plan.duplicate_hashes),
        sum(e.unidentified for e in plan.expected),
        "\r\n".join(lines) + "\r\n",
    )
