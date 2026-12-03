"""An in-memory index over one read-model snapshot (`readmodel.v1`), for exact reference matching.

Job numbers match any job, open or closed: a mail about a closed job is still about that job.
Containers, air waybills, purchase orders, invoices and bills match open jobs only, because a container is
reused across jobs over time. A match is exact; no fuzzy matching exists.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from emh.domain.enums import RefKind
from emh.domain.errors import DomainError
from emh.domain.refs import labeled


@dataclass(frozen=True, slots=True)
class JobFacts:
    job_number: str
    is_open: bool
    parties: frozenset[str]  # organization codes that are a party of the job


def _awb_norm(value: str) -> str:
    digits = "".join(ch for ch in value if ch.isdigit())
    return f"{digits[:3]}-{digits[3:]}" if len(digits) == 11 else value


@dataclass(frozen=True, slots=True)
class ReadModelIndex:
    snapshot_sha256: str
    jobs: Mapping[str, JobFacts]
    by_kind: Mapping[RefKind, Mapping[str, frozenset[str]]]

    @classmethod
    def build(cls, readmodel: Mapping[str, Any]) -> "ReadModelIndex":
        """Build from a snapshot already validated against `readmodel.v1`."""
        snapshot = readmodel.get("snapshot") or {}
        sha = snapshot.get("sha256", "")
        jobs: dict[str, JobFacts] = {}
        index: dict[RefKind, defaultdict[str, set[str]]] = {k: defaultdict(set) for k in RefKind}
        raw_jobs: Sequence[Mapping[str, Any]] = readmodel.get("jobs") or []
        for job in raw_jobs:
            number = str(job["job_number"])
            if number in jobs:
                raise DomainError("readmodel.duplicate_job", f"job {number} appears twice")
            parties = {str(job[k]) for k in ("customer_org_code", "carrier_org_code") if job.get(k)}
            parties |= {str(p) for p in job.get("party_org_codes") or []}
            is_open = job.get("status") == "open"
            jobs[number] = JobFacts(number, is_open, frozenset(parties))
            index[RefKind.CW_JOB][number].add(number)
            if not is_open:
                continue
            for value in job.get("containers") or []:
                index[RefKind.CONTAINER][str(value).upper()].add(number)
            for value in job.get("air_waybills") or []:
                index[RefKind.AWB][_awb_norm(str(value))].add(number)
            for value in job.get("purchase_orders") or []:
                index[RefKind.PO][labeled.normalize(str(value))].add(number)
            for value in job.get("supplier_invoice_references") or []:
                index[RefKind.INVOICE][labeled.normalize(str(value))].add(number)
            if job.get("house_bill_of_lading"):
                index[RefKind.HBL][labeled.canonical(RefKind.HBL, str(job["house_bill_of_lading"]))].add(number)
            if job.get("master_bill_of_lading"):
                index[RefKind.MBL][labeled.canonical(RefKind.MBL, str(job["master_bill_of_lading"]))].add(number)
        frozen = {k: {v: frozenset(s) for v, s in d.items()} for k, d in index.items()}
        return cls(sha, jobs, frozen)

    def match(self, kind: RefKind, value_norm: str) -> frozenset[str]:
        return self.by_kind.get(kind, {}).get(value_norm, frozenset())

    def is_party(self, job_number: str, org_code: str) -> bool:
        job = self.jobs.get(job_number)
        return job is not None and org_code in job.parties
