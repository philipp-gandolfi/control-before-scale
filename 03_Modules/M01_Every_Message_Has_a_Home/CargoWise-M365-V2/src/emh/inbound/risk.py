"""The high-risk scan, first and always (Design 2A.9, EM07 G-M01, U6).

One scanner, in code and not switchable from the rule file, runs on the new part and the subject of every message
before intent (IN5) and drafts (IN7), whatever the class. A `status_inquiry` that also announces a new account is high
risk. Phrases are matched as whole words, on the folded text and on the text with confusable characters mapped, so a
Cyrillic letter in «bank» does not hide it.

Triggers: bank details or payment route changed, an urgent release or approval, a new delivery address or consignee,
a `Reply-To` that is not an organization of the job, a sender domain that is neither an organization of the job nor
any organization V2 knows (a stranger to the job; C6 v2), and a domain that resembles a known one.

Lookalike domains compare the registrable domain only (a subdomain of the same domain is the same organization):
- labels under five characters are ignored
- from five characters: the TR39 skeleton, case-folded (U6), so `kinward-0nline` meets `kinward-online`
- from eight characters: edit distance one (omission, insertion, replacement, transposition, repetition,
  hyphenation), embedding of the known label, and a top-level swap
The public suffixes are data (MODEL: example.com, example.net, example.org); the Public Suffix List is not vendored.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from emh.domain.enums import HighRiskReason
from emh.domain.normalize import ConfusableTable, normalize_for_recognition

PHRASES: Mapping[HighRiskReason, tuple[str, ...]] = {
    HighRiskReason.BANK_CHANGE: (
        "new bank account", "changed our bank", "bank details have changed", "updated bank details", "new bank details",
        "new iban", "change of bank", "nueva cuenta bancaria", "cambio de cuenta bancaria", "nuevos datos bancarios",
        "cambio de banco", "nouveau compte bancaire", "nouvelles coordonnées bancaires", "changement de coordonnées bancaires",
        "nouvel iban", "changement de banque", "ya no usamos la cuenta", "nos coordonnées bancaires",
        "neue bankverbindung", "geänderte bankverbindung", "bankverbindung hat sich geändert", "neue iban",
        "iban has changed", "iban changed", "iban geändert", "neue iban lautet", "cuenta bancaria es nueva",
        "compte bancaire est nouveau",
        "nova conta bancária", "novos dados bancários", "mudança de conta bancária", "novo iban",
    ),
    HighRiskReason.PAYMENT_ROUTE_CHANGE: (
        "send payment to", "pay to the following account", "remit payment to", "payment instructions have changed",
        "realice el pago a", "transfiera el pago a", "nuevas instrucciones de pago", "veuillez effectuer le paiement sur",
        "nouvelles instructions de paiement", "virement sur le compte",
    ),
    HighRiskReason.URGENT_RELEASE: (
        "urgent release", "release immediately", "release the cargo today", "release the container now", "approve immediately",
        "liberación urgente", "liberar de inmediato", "liberar hoy", "apruebe de inmediato", "libération urgente",
        "débloquer immédiatement", "libérer aujourd'hui", "approuver immédiatement", "release confirmation",
        "confirm the release", "confirm release", "release authority", "authority to release", "collection authority",
        "authorize the release", "authorise the release", "release requested", "please hand over the cargo",
        "please hand over the container", "please hand over the shipment", "bitte um freigabe", "bitten um freigabe",
        "freigabe erteilen",
        "confirmación de liberación", "autorización de liberación", "autorizar la liberación", "liberar la carga",
        "confirmation de libération", "autorisation de libération", "bon à enlever", "autoriser l'enlèvement",
        "freigabe bestätigen", "freigabebestätigung", "sofort freigeben", "confirmação de liberação",
        "autorização de liberação", "liberação urgente", "liberar hoje",
    ),
    HighRiskReason.DELIVERY_ADDRESS_CHANGE: (
        "new delivery address", "change the delivery address", "deliver to a different address", "nueva dirección de entrega",
        "cambiar la dirección de entrega", "nouvelle adresse de livraison", "changer l'adresse de livraison",
    ),
    HighRiskReason.CONSIGNEE_CHANGE: (
        "change the consignee", "new consignee", "cambio de consignatario", "nuevo consignatario", "changement de destinataire",
        "nouveau destinataire",
    ),
}  # fmt: skip
# An account named beside a word of change, in one sentence, is a bank change (EM23 G-F95): the noun alone is a standing
# signature line or an ordinary remittance, and stays no trigger. A strong word of change may stand anywhere in the
# sentence; a weak one (new, update, closed and their forms) only right before the noun, or as its predicate right after
# it ("is new", "has been updated", "ist neu"; EM24 G-F106, G-F107): "the new charges from our bank account" is no change.
ACCOUNT_NOUNS = (
    "remittance account", "vendor master", "bank destination", "bank account", "account details", "cuenta de cobro",
    "datos de pago", "maestro de proveedores", "cuenta de destino", "compte de règlement", "fichier fournisseur",
    "coordonnées de paiement", "compte de destination", "bankverbindung", "kontoverbindung", "conta bancária",
    "dados de pagamento",
)  # fmt: skip
CHANGE_WORDS = (
    "change", "changed", "changes", "changing", "new", "update", "updated", "updating", "replaced", "replacement",
    "retired", "retiring", "out of date", "no longer", "closed", "cambio", "cambiado", "nueva", "nuevo", "nuevos",
    "nuevas", "actualizado", "actualizar", "ya no", "reemplazo", "changement", "changé", "nouveau", "nouvelle",
    "nouvelles", "remplacé", "mis à jour", "geändert", "neue", "neuer", "aktualisiert", "mudança", "mudou", "nova",
    "novo", "novos", "atualizado",
)  # fmt: skip
WEAK = frozenset({
    "new", "update", "updated", "updating", "closed", "nueva", "nuevo", "nuevos", "nuevas", "nouveau", "nouvelle",
    "nouvelles", "neue", "neuer", "nova", "novo", "novos", "neu",
})  # fmt: skip
PREDICATE = frozenset({"is", "are", "was", "has", "have", "been", "ist", "sind", "wurde", "es", "est", "ha", "a", "été"})
SENTENCE = re.compile(r"[.!?;\n]+")


def _fold(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _has(phrase: str, text: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(_fold(phrase))}(?!\w)", text) is not None


def content_reasons(texts: Iterable[str], confusables: ConfusableTable | None) -> set[HighRiskReason]:
    found: set[HighRiskReason] = set()
    for text in texts:
        variants = {_fold(text), _fold(normalize_for_recognition(text, confusables).text)}
        for reason, phrases in PHRASES.items():
            if any(_has(p, v) for p in phrases for v in variants):
                found.add(reason)
        for variant in {text, normalize_for_recognition(text, confusables).text}:
            if any(_account_changes(sentence) for sentence in SENTENCE.split(variant)):
                found.add(HighRiskReason.BANK_CHANGE)
    return found


def _tokens(text: str) -> list[str]:
    return re.findall(r"\w+", _fold(text))


def _account_changes(sentence: str) -> bool:
    folded = _fold(sentence)
    nouns = [n for n in ACCOUNT_NOUNS if _has(n, folded)]
    if not nouns:
        return False
    if any(_has(w, folded) for w in CHANGE_WORDS if _fold(w) not in WEAK):
        return True
    tokens = _tokens(sentence)
    for noun in nouns:
        part = _tokens(noun)
        for i in range(len(tokens) - len(part) + 1):
            if tokens[i : i + len(part)] != part:
                continue
            if i and tokens[i - 1] in WEAK:
                return True
            after, j = tokens[i + len(part) : i + len(part) + 4], 0
            while j < len(after) and after[j] in PREDICATE:  # "is new", "has been updated", right after the noun
                j += 1
            if j and j < len(after) and after[j] in WEAK:
                return True
    return False


def domain_of(address: str | None) -> str | None:
    """The domain as written: case stays, because the skeleton compares what a person sees (U6)."""
    if not address or "@" not in address:
        return None
    return address.rsplit("@", 1)[1].strip().rstrip(".") or None


@dataclass(frozen=True, slots=True)
class Registrable:
    label: str  # as written
    suffix: str  # lower case

    @property
    def domain(self) -> str:
        return f"{self.label.lower()}.{self.suffix}"


def registrable(domain: str, suffixes: Sequence[str]) -> Registrable:
    """The label just left of the longest matching public suffix; without one, the last label is the suffix."""
    d = domain.rstrip(".")
    low = d.lower()
    best = max((s for s in suffixes if low.endswith("." + s)), key=len, default=None)
    if best is None:
        head, _, tail = d.rpartition(".")
        return Registrable(head.rsplit(".", 1)[-1], tail.lower())
    head = d[: len(d) - len(best) - 1]
    return Registrable(head.rsplit(".", 1)[-1], best)


def _skeleton(label: str, confusables: ConfusableTable | None) -> str:
    """The TR39 skeleton of the label as written, case-folded, and once more to a fixed point (U6)."""
    if confusables is None:
        return label.casefold()
    once = confusables.skeleton(label).casefold()
    return confusables.skeleton(once).casefold()


def _distance_one(a: str, b: str) -> bool:
    """Damerau-Levenshtein distance exactly one (optimal string alignment)."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    return any(long_[:i] + long_[i + 1 :] == short for i in range(len(long_)))


def lookalike(candidate: str, known: Iterable[str], suffixes: Sequence[str], confusables: ConfusableTable | None) -> bool:
    c = registrable(candidate, suffixes)
    cl = c.label.lower()
    for k in {registrable(x, suffixes) for x in known}:
        kl = k.label.lower()
        if c.domain == k.domain or len(kl) < 5 or len(cl) < 5:
            continue
        if cl != kl and _skeleton(c.label, confusables) == _skeleton(k.label, confusables):
            return True
        if len(kl) >= 8:
            if cl == kl:  # the same label under another suffix: a top-level swap
                return True
            if _distance_one(cl, kl) or cl.replace("-", "") == kl.replace("-", "") or kl in cl:
                return True  # omission, insertion, replacement, transposition, repetition, hyphenation, embedding
    return False


@dataclass(frozen=True, slots=True)
class RiskInput:
    new_part: str  # what the sender wrote: new part, signature, disclaimer, HTML alternative, hidden HTML (EM12 G-F04)
    subject: str
    sender: str
    reply_to: str | None
    job_domains: frozenset[str] | None  # the organizations of the job named in the message, when one is named
    known_domains: frozenset[str]  # partners from the read model and Kinward Freight's own domains


def scan(r: RiskInput, suffixes: Sequence[str], confusables: ConfusableTable | None) -> list[HighRiskReason]:
    reasons = content_reasons([r.new_part, r.subject], confusables)
    sender_domain = domain_of(r.sender)
    reply_domain = domain_of(r.reply_to)
    for d in (sender_domain, reply_domain):
        if d is not None and lookalike(d, r.known_domains, suffixes, confusables):
            reasons.add(HighRiskReason.LOOKALIKE_DOMAIN)
    if r.job_domains is not None:
        job = {registrable(d, suffixes).domain for d in r.job_domains}
        known = {registrable(d, suffixes).domain for d in r.known_domains}
        sender = None if sender_domain is None else registrable(sender_domain, suffixes).domain
        if sender is not None and sender not in job and sender not in known:  # a stranger to the job (C6 v2, decision 236)
            reasons.add(HighRiskReason.SENDER_DOMAIN_MISMATCH)
        if reply_domain is not None and registrable(reply_domain, suffixes).domain not in job:
            reasons.add(HighRiskReason.REPLY_TO_MISMATCH)
    return sorted(reasons)
