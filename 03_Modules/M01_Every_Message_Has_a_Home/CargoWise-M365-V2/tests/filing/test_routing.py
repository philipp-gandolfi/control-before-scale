"""The template folder a message belongs in (Design 2B.1), keyed like the folder that provisioning creates."""

import copy

from filing_support import BOX, TEMPLATE, TEMPLATE_V3, TEMPLATE_V4

from emh.domain.enums import MessageClass
from emh.filing import routing
from emh.filing.review_folder import NOISE_PURPOSE, review_folder
from emh.filing.routing import Destination
from emh.templates.plan import plan

T = "template:ocean-import-clerk"


def dest(cls: MessageClass, *, client: str | None = "CUS-KEL", has_job: bool = True, documents: tuple[str, ...] = ()) -> object:
    found = routing.destination(TEMPLATE, cls, client=client, has_job=has_job, documents=documents)
    return found.business_id if isinstance(found, Destination) else found


def test_every_route_of_the_model_template_names_its_folder_by_purpose() -> None:
    assert dest(MessageClass.STATUS_INQUIRY) == f"{T}|client:CUS-KEL|purpose:shipments"
    assert dest(MessageClass.BOOKING_OR_ORDER) == f"{T}|client:CUS-KEL|purpose:po"
    assert dest(MessageClass.SUPPLIER_INVOICE) == f"{T}|client:CUS-KEL|purpose:billing"
    assert dest(MessageClass.QUOTE_OR_RATE_REQUEST, client=None, has_job=False) == f"{T}|area:20|purpose:open"
    assert dest(MessageClass.NOISE_NEWSLETTER, client=None) == f"{T}|area:90"
    assert dest(MessageClass.NOISE_AUTO_REPLY, client=None) == f"{T}|area:90|purpose:noise"
    assert dest(MessageClass.NOISE_NDR, client=None) == f"{T}|area:90|purpose:noise"


def test_branches_by_job_and_by_document_type() -> None:
    assert dest(MessageClass.CARRIER_NOTICE) == f"{T}|client:CUS-KEL|purpose:shipments"
    assert dest(MessageClass.CARRIER_NOTICE, client=None, has_job=False) == f"{T}|area:30"
    assert dest(MessageClass.DOCUMENT_RECEIVED, documents=("proof_of_delivery",)) == f"{T}|client:CUS-KEL|purpose:pod"
    assert dest(MessageClass.DOCUMENT_RECEIVED, documents=("bill_of_lading",)) == f"{T}|client:CUS-KEL|purpose:shipments"


def test_what_the_template_does_not_file() -> None:
    assert dest(MessageClass.BANK_DETAIL_CHANGE) == "review"
    assert dest(MessageClass.NOISE_SPAM_PHISH) == "review"
    assert dest(MessageClass.EXCEPTION_DELAY) == f"{T}|client:CUS-KEL|purpose:shipments"  # version 5 (EM16 G-F48)
    assert dest(MessageClass.EXCEPTION_CUSTOMS_HOLD, client=None) == f"{T}|area:40"
    older = routing.destination(TEMPLATE_V4, MessageClass.EXCEPTION_DELAY, client="CUS-KEL", has_job=True)
    assert older == "unrouted"  # version 4 has no route: it stays in the inbox
    assert dest(MessageClass.STATUS_INQUIRY, client=None) == "no_client_folder"  # not one of the desk's clients
    partial = copy.deepcopy(TEMPLATE)
    partial["routing"]["carrier_notice"] = {"with_job": "client/2 Shipments"}
    found = routing.destination(partial, MessageClass.CARRIER_NOTICE, client=None, has_job=False)
    assert found == "unrouted"
    assert routing.folder(TEMPLATE, "client/9 Nowhere", client="CUS-KEL") == "unrouted"
    assert routing.folder(TEMPLATE, "70 Nowhere", client=None) == "unrouted"
    assert routing.folder(TEMPLATE, "99 Personal", client=None) == "unrouted"  # never a target (U10)
    assert routing.folder(TEMPLATE, "20 Quotes/29 Nowhere", client=None) == "unrouted"


def test_a_destination_is_the_folder_provisioning_creates() -> None:
    planned = {p.business_id: p.label(BOX) for p in plan(TEMPLATE, {"CUS-KEL": "Kelmora Vessels"}, {"CUS-KEL": "A1"})}
    for cls in MessageClass:
        found = routing.destination(TEMPLATE, cls, client="CUS-KEL", has_job=True, documents=("proof_of_delivery",))
        if isinstance(found, Destination):
            assert planned[found.business_id] == found.label(BOX), cls


def test_the_expiry_folder_and_the_review_folder() -> None:
    expired = routing.expiry(TEMPLATE)
    assert isinstance(expired, Destination) and expired.business_id == f"{T}|area:20|purpose:expired"
    elsewhere = copy.deepcopy(TEMPLATE)
    elsewhere["quotes"]["on_expiry"]["move_to"] = "90 Read later"
    found = routing.expiry(elsewhere)
    assert isinstance(found, Destination) and found.business_id == f"{T}|area:90"
    folder = review_folder(TEMPLATE)
    assert folder is not None and folder.business_id == f"{T}|area:90|purpose:{NOISE_PURPOSE}"
    assert folder.name == "90 Read later/91 Duplicates and noise"
    assert review_folder(TEMPLATE_V3) is None  # version 3 has none: duplicates stay where they are
    twice = copy.deepcopy(TEMPLATE)
    twice["areas"][4]["children"] = [{"name": "81 Noise", "purpose": NOISE_PURPOSE}]
    assert twice["areas"][4]["code"] == "80" and review_folder(twice) is None  # two candidates: no guess
