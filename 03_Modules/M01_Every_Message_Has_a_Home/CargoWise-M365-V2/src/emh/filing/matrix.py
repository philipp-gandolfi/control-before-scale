"""The filing matrix (Design 4.1): nine fields per data type, as data in `config/examples/filing-matrix.yaml`.

- Data type, home, key, owner, retention, label, legal hold, access and evidence, for every data type once.
- Retention names a record class. Kinward Freight's compliance sets the length per class, legal entity, regulated role and
  trigger (EM08-35, EM08-36, EM08-81, EM08-Q17); V2 applies no duration. The only number allowed is a proposal for
  compliance to sign (the scorecards' three years).
- While eDocs writes are off (ENT2), a row whose home is eDocs names where the record lives until then.
- Every message class maps to one data type, or to `none` when a person decides: spam and phishing, and what the
  template keeps in the inbox for review, are never filed by a rule.
- Attachments map by document type. A message from the branch's own domain without a job is internal mail.

The schema is local to the package (`filing-matrix.v1`) until config.v1 takes the matrix over with revision 7.
The ten filing cases of EM03 (F01 to F10) are the acceptance tests of this matrix (`tests/filing/test_f01_f10.py`).
"""

import json
from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from emh.domain.enums import MessageClass
from emh.inbound.followup import DOCUMENT_NAMES

STRICT = ConfigDict(extra="forbid", strict=True, frozen=True)
Code = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,47}$")]
Label = Annotated[str, StringConstraints(pattern=r"^[A-Z][A-Za-z ]{1,47}$")]


class DataType(StrEnum):
    SHIPMENT_CORRESPONDENCE = "shipment_correspondence"
    SHIPMENT_DOCUMENTS = "shipment_documents"
    CUSTOMS_RECORDS = "customs_records"
    QUOTES = "quotes"
    SUPPLIER_INVOICES = "supplier_invoices"
    INTERNAL_MAIL = "internal_mail"
    NOISE = "noise"
    V2_DATA = "v2_data"
    SCORECARDS = "scorecards"
    CONTROLLED_DOCUMENTS = "controlled_documents"  # EM03 F02
    PST_ORIGINALS = "pst_originals"  # EM03 F10, Design 4.3


class Home(StrEnum):
    CARGOWISE_EDOCS = "cargowise_edocs"
    MAILBOX_FOLDER = "mailbox_folder"
    INVOICE_PORTAL = "invoice_portal"
    AZURE_SQL = "azure_sql"
    SHAREPOINT_LIBRARY = "sharepoint_library"
    SOURCE_ARCHIVE = "source_archive"


class Basis(StrEnum):
    RECORD_CLASS = "record_class"
    CBP_CLASS = "cbp_class"  # 19 CFR 111.23 and the entry records (F35)
    COMPLIANCE = "compliance"
    FINANCE_POLICY = "finance_policy"
    SHORTEST_PERMITTED = "shortest_permitted"
    AUDIT_NEED = "audit_need"
    RECORDS_APPROVAL = "records_approval"
    PROPOSAL = "proposal"  # a length proposed for compliance to sign, never applied by V2


EDOCS_TYPES = frozenset({DataType.SHIPMENT_CORRESPONDENCE, DataType.SHIPMENT_DOCUMENTS, DataType.CUSTOMS_RECORDS})
NEVER_BY_RULE = frozenset(
    {
        MessageClass.NOISE_SPAM_PHISH,  # the security verdict at the door (O10)
        MessageClass.BANK_DETAIL_CHANGE,
        MessageClass.APPROVAL_OR_RELEASE,
        MessageClass.UNCLEAR,
    }
)


class Retention(BaseModel):
    model_config = STRICT
    basis: Basis
    record_class: Code
    proposed_years: Annotated[int, Field(ge=1, le=30)] | None = None

    @model_validator(mode="after")
    def _no_duration(self) -> Self:
        if (self.basis is Basis.PROPOSAL) != (self.proposed_years is not None):
            raise ValueError("only a proposal names years, and a proposal names them")
        return self


class Row(BaseModel):
    model_config = STRICT
    data_type: DataType
    home: Home
    home_until_edocs: Home | None = None
    key: Code
    owner: Code
    retention: Retention
    label: Label | None
    legal_hold: Code
    access: Annotated[list[Code], Field(min_length=1)]
    evidence: Code

    @model_validator(mode="after")
    def _until_edocs(self) -> Self:
        if (self.home is Home.CARGOWISE_EDOCS) != (self.home_until_edocs is not None):
            raise ValueError("a row homed in eDocs says where the record lives until ENT2, and only such a row")
        if self.home_until_edocs is Home.CARGOWISE_EDOCS:
            raise ValueError("until eDocs writes, the record cannot live in eDocs")
        return self


class FilingMatrix(BaseModel):
    model_config = STRICT
    schema_version: Literal["filing-matrix.v1"]
    rows: Annotated[list[Row], Field(min_length=1)]
    classes: dict[MessageClass, DataType | Literal["none"]]
    documents: dict[Code, DataType]
    internal: Literal[DataType.INTERNAL_MAIL]

    @model_validator(mode="after")
    def _complete(self) -> Self:
        kinds = [r.data_type for r in self.rows]
        if sorted(kinds) != sorted(DataType):
            raise ValueError("every data type has exactly one row")
        if set(self.classes) != set(MessageClass):
            raise ValueError("every message class maps to a data type or to none")
        ruled = sorted(c.value for c in NEVER_BY_RULE if self.classes[c] != "none")
        if ruled:
            raise ValueError(f"a person decides these, never a rule: {ruled}")
        if not set(self.documents) <= set(DOCUMENT_NAMES):
            raise ValueError("a document type the receiving end does not recognize")
        return self

    @classmethod
    def load(cls, path: Path) -> "FilingMatrix":
        return cls.model_validate_json(json.dumps(yaml.safe_load(path.read_text(encoding="utf-8"))))

    @property
    def by_type(self) -> Mapping[DataType, Row]:
        return {r.data_type: r for r in self.rows}

    def row(self, data_type: DataType) -> Row:
        return self.by_type[data_type]

    def data_type(self, message_class: MessageClass, *, has_job: bool, internal: bool) -> DataType | None:
        """The data type of a message, or None when a person decides."""
        found = self.classes[message_class]
        if found == "none":
            return None
        if internal and not has_job and found is DataType.SHIPMENT_CORRESPONDENCE:
            return self.internal
        return found

    def document_type(self, document_type: str | None) -> DataType | None:
        """The data type of an attachment by its document type; None for a type the matrix does not file."""
        return None if document_type is None else self.documents.get(document_type)

    def home_now(self, data_type: DataType, *, edocs_write: bool) -> Home:
        """Where the record lives today: eDocs only once writes are on (ENT2)."""
        r = self.row(data_type)
        before = None if edocs_write else r.home_until_edocs  # set exactly on the rows homed in eDocs
        return before or r.home
