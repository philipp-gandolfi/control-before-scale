"""IN6 follow-up (Design 2A.10, Engineering Standard 1.9): the facts a message brings to a wait, for the domain's
ordered fact function. Status comes from facts, in both directions.

Never close: an out-of-office reply, a delivery report, a read receipt, a reply that only quotes our request, a mail
about another job, an automation signal. «Not yet» resets the deadline. An attachment whose name matches the requested
document moves the wait to review by a person; V2.0 never reads the attachment. Our first sent reply answers a client.
"""

import re
import unicodedata
from collections.abc import Mapping

from emh.domain.facts import Fact, FactKind
from emh.inbound.mime import Parsed
from emh.inbound.separate import Parts

OUT_OF_OFFICE_SUBJECTS = (
    "automatic reply", "auto reply", "autoreply", "out of office", "respuesta automática", "fuera de la oficina",
    "réponse automatique", "absence du bureau",
)  # fmt: skip
NOT_YET = ("not yet", "not ready yet", "still waiting", "todavía no", "aún no", "pas encore", "toujours pas")
# Attachment names per requested document type (MODEL): the name decides, never the content (V2.0).
DOCUMENT_NAMES: Mapping[str, tuple[str, ...]] = {
    "commercial_invoice": ("commercial invoice", "commercial_invoice", "factura comercial", "facture commerciale", "ci_"),
    "packing_list": ("packing list", "packing_list", "lista de empaque", "liste de colisage", "pl_"),
    "bill_of_lading": ("bill of lading", "bill_of_lading", "conocimiento de embarque", "connaissement", "bl_"),
    "proof_of_delivery": ("proof of delivery", "proof_of_delivery", "pod", "prueba de entrega", "preuve de livraison"),
    "certificate_of_origin": ("certificate of origin", "certificado de origen", "certificat d'origine", "coo_"),
    "terminal_sheet": ("terminal sheet", "terminal receipt", "interchange receipt", "eir_"),  # C4 v2, EM03 F07 (MODEL)
}


def _fold(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().replace("-", " ").split())


def _has(phrase: str, text: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(_fold(phrase))}(?!\w)", _fold(text)) is not None


def out_of_office(parsed: Parsed) -> bool:
    auto = parsed.headers.get("auto-submitted", "no").strip().lower()
    subject = _fold(parsed.subject)
    return (
        auto.startswith("auto-replied")
        or "x-auto-response-suppress" in parsed.headers
        or subject.startswith(tuple(_fold(s) for s in OUT_OF_OFFICE_SUBJECTS))
    )


def document_type_of(name: str) -> str | None:
    folded = _fold(name.replace("_", " ")) + " " + name.lower()
    for doc, names in DOCUMENT_NAMES.items():
        if any(_has(n, folded) or (n.endswith("_") and name.lower().startswith(n)) for n in names):
            return doc
    return None


def message_facts(parsed: Parsed, parts: Parts, *, requested_type: str | None, other_job: bool, automation: bool) -> list[Fact]:
    """The message facts for the wait this message answers, before ranking (domain `facts.apply_message`)."""
    out: list[Fact] = []
    if out_of_office(parsed):
        out.append(Fact(FactKind.OUT_OF_OFFICE))
    if parsed.report_type == "delivery-status":
        out.append(Fact(FactKind.DELIVERY_REPORT))
    if parsed.report_type == "disposition-notification":
        out.append(Fact(FactKind.READ_RECEIPT))
    if not parts.new and parts.quoted:
        out.append(Fact(FactKind.QUOTE_ONLY_REPLY))
    if other_job:
        out.append(Fact(FactKind.OTHER_JOB_MAIL))
    if automation and not out:
        out.append(Fact(FactKind.AUTOMATION_SIGNAL))
    if any(_has(p, parts.new) for p in NOT_YET):
        out.append(Fact(FactKind.NOT_YET))
    for a in parsed.attachments:
        out.append(
            Fact(FactKind.REQUESTED_ATTACHMENT, document_type=document_type_of(a.name) or "other", requested_type=requested_type)
        )
    return out
