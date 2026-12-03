"""IN4: quote, provenance, signature and disclaimer separation in EN, ES and FR (DE and PT prepared and off),
subject prefixes, language detection, the thread memory and reference extraction."""

from pathlib import Path

import pytest

from emh.domain.enums import Evidence, Location, RefKind
from emh.domain.readmodel import ReadModelIndex
from emh.domain.refs.recognize import Recognizer
from emh.inbound import references, separate
from emh.inbound.mime import Attachment
from emh.inbound.separate import MarkerSet
from emh.inbound.threads import ThreadEntry, ThreadMemory

ROOT = Path(__file__).resolve().parents[2]
MARKERS = MarkerSet.load(ROOT / "config/examples/quote-markers.yaml")

# fmt: off
REPLIES = {
    "en": "Where is S900000010 now?\n\nOn Mon, Nov 30, 2026 at 9:00 AM John Doe (MODEL) <jd@kinward-model.example.org> wrote:\n> Your job S900000011",
    "es": "¿Dónde está S900000010?\n\nEl lun, 30 nov 2026 a las 9:00, John Doe (MODEL) escribió:\n> Su embarque S900000011",
    "fr": "Où en est S900000010 ?\n\nLe lun. 30 nov. 2026 à 09:00, John Doe (MODEL) a écrit :\n> Votre envoi S900000011",
}
OUTLOOK = {
    "en": "Please update S900000010.\n\nFrom: John Doe (MODEL)\nSent: Monday, November 30, 2026 9:00 AM\nTo: Desk\nSubject: S900000011\n\nOld text",
    "es": "Favor actualizar S900000010.\n\nDe: John Doe (MODEL)\nEnviado: lunes, 30 de noviembre de 2026 9:00\nPara: Desk\nAsunto: S900000011\n\nTexto",
    "fr": "Merci de mettre à jour S900000010.\n\nDe : John Doe (MODEL)\nEnvoyé : lundi 30 novembre 2026 09:00\nÀ : Desk\nObjet : S900000011\n\nTexte",
}
# fmt: on


@pytest.mark.parametrize("lang", ["en", "es", "fr"])
def test_reply_headers_cut_the_quote_in_each_active_language(lang: str) -> None:
    parts = separate.split(REPLIES[lang], MARKERS)
    assert "S900000010" in parts.new and "S900000011" not in parts.new and "S900000011" in parts.quoted
    assert (parts.kind, parts.marker_language, parts.unsplittable) == ("reply", lang, False)


@pytest.mark.parametrize("lang", ["en", "es", "fr"])
def test_outlook_header_blocks_cut_the_quote_in_each_active_language(lang: str) -> None:
    parts = separate.split(OUTLOOK[lang], MARKERS)
    assert "S900000011" in parts.quoted and "S900000011" not in parts.new and parts.marker_language == lang


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("See below.\n---------- Forwarded message ---------\nFrom: x\nDate: y\nSubject: z\nTo: w\n\nBody S900000011", "en"),
        ("Ver abajo.\n---------- Mensaje reenviado ---------\nDe: x\nFecha: y\nAsunto: z\nPara: w\n\nCuerpo S900000011", "es"),
        ("Voir ci-dessous.\n-------- Message transféré --------\nDe : x\nDate : y\nObjet : z\nÀ : w\n\nCorps S900000011", "fr"),
    ],
)
def test_forward_separators_and_the_forwarded_body(text: str, lang: str) -> None:
    parts = separate.split(text, MARKERS)
    assert parts.kind == "forward" and parts.marker_language == lang
    assert parts.forwarded.endswith("S900000011") and not parts.forwarded.startswith(("From", "De", "Date"))


@pytest.mark.parametrize(
    "text",
    [
        "Bitte S900000010.\n\nAm 30.11.2026 um 09:00 schrieb John Doe (MODEL):\n> alt",
        "Por favor S900000010.\n\nEm 30/11/2026 09:00, John Doe (MODEL) escreveu:\n> antigo",
        "Bitte.\n-----Ursprüngliche Nachricht-----\nVon: x",
        "Text.\n----- Something else entirely -----\nold",
    ],
)
def test_prepared_languages_and_unknown_separators_are_unsplittable(text: str) -> None:
    assert separate.split(text, MARKERS).unsplittable


def test_quote_prefixes_signatures_and_disclaimers() -> None:
    text = (
        "Where is S900000010?\n> S900000011 was yours\nBest regards,\nNella Vesper (MODEL)\nS900000012 direct line\n"
        "This e-mail and any attachments are confidential. Ref S900000013"
    )
    parts = separate.split(text, MARKERS)
    assert parts.new == "Where is S900000010?" and parts.quoted == "> S900000011 was yours"
    assert parts.signature.startswith("Best regards,") and "S900000012" in parts.signature
    assert "S900000013" in parts.disclaimer and parts.kind == "reply"
    dashed = separate.split("Hello S900000010\n-- \nNella\nS900000014", MARKERS)
    assert dashed.new == "Hello S900000010" and "S900000014" in dashed.signature and dashed.kind == "plain"
    for closing in ("Saludos cordiales,", "Cordialement", "Thanks"):
        assert separate.split(f"S900000010\n{closing}\nS900000015", MARKERS).signature.endswith("S900000015")


def test_a_closing_word_inside_a_sentence_is_not_a_signature() -> None:
    parts = separate.split("Thanks for the update on S900000010, where is it now?", MARKERS)
    assert parts.new.startswith("Thanks for") and parts.signature == ""


def test_provenance_moves_prose_from_the_thread_into_the_quote() -> None:
    earlier = "Dear client, your shipment on job S900000011 left the terminal this morning and is on schedule."
    text = f"{earlier}\nAnd S900000010?"
    parts = separate.split(text, MARKERS, thread_texts=[earlier], provenance_min_chars=64)
    assert parts.new == "And S900000010?" and earlier in parts.quoted and parts.kind == "reply"
    short = separate.split("left the terminal\nAnd S900000010?", MARKERS, thread_texts=[earlier], provenance_min_chars=64)
    assert "left the terminal" in short.new  # under 64 characters a phrase is not provenance


def test_subject_prefixes_are_removed_repeatedly() -> None:
    assert separate.clean_subject("RE: Fwd: RE[2]: AW: WG: RV: TR: R: Status S900000010", MARKERS) == ("Status S900000010", True)
    assert separate.clean_subject("Re: Status", MARKERS) == ("Status", False)
    assert separate.clean_subject("Status S900000010", MARKERS) == ("Status S900000010", False)
    assert separate.clean_subject("Réf: x", MARKERS)[0] == "Réf: x"  # not a prefix in the table


def test_language_detection_uses_the_active_stopwords() -> None:
    assert separate.detect_language("Where is the container? Thanks", MARKERS) == "en"
    assert separate.detect_language("¿Dónde está el envío? Por favor, gracias", MARKERS) == "es"
    assert separate.detect_language("Bonjour, merci pour votre envoi", MARKERS) == "fr"
    assert separate.detect_language("S900000010", MARKERS) == "en"
    assert separate.detect_language("Wo ist die Sendung, bitte danke", MARKERS, default="fr") == "fr"  # DE is off


def test_the_thread_memory_finds_our_job_and_unknown_ids() -> None:
    mem = ThreadMemory()
    mem.add(
        "<sent-1@kinward-model.example.org>",
        ThreadEntry("We need the invoice", "S900000010", "wi-1", "staff:0a1b2c3d4e5f6071", True),
    )
    mem.add("<recv-1@kelmora.example.net>", ThreadEntry("Here it is", None, "wi-2", "staff:1b2c3d4e5f607182", False))
    mem.add("no-at-sign", ThreadEntry("ignored", None, None, None, False))
    v = mem.view("<sent-1@kinward-model.example.org>", ["<old@archive.example.com>", "<recv-1@kelmora.example.net>"])
    assert v.parent_job == "S900000010" and v.parent_workitem_id == "wi-1" and v.owner_ref == "staff:0a1b2c3d4e5f6071"
    assert v.unknown_ids == ("<old@archive.example.com>",) and len(v.texts) == 2
    v2 = mem.view("<recv-1@kelmora.example.net>", ["<sent-1@kinward-model.example.org>"])
    assert v2.parent_job == "S900000010" and v2.parent_workitem_id == "wi-2"
    empty = mem.view(None, [])
    assert empty.parent_job is None and empty.parent_workitem_id is None and empty.texts == ()


def test_references_come_with_their_location_and_the_thread_quotes_tokens(index: ReadModelIndex) -> None:
    parts = separate.split("Status of S900000001 and S900000002?\nBest regards,\nS900000003", MARKERS)
    refs = references.extract(
        parts,
        "S900000001",
        attachments=[Attachment("S900000004.pdf", 10, "application/pdf", None)],
        recognizer=Recognizer(index=index),
        index=index,
        thread_texts=["we wrote about S900000002 before"],
    )
    by = {(r.value_norm, r.location): r for r in refs if r.kind is RefKind.CW_JOB}
    assert by[("S900000001", Location.NEW)].evidence is Evidence.E2
    assert by[("S900000002", Location.QUOTED)].evidence is Evidence.NONE  # seen in the thread
    assert by[("S900000001", Location.SUBJECT)].evidence is Evidence.E3
    assert by[("S900000003", Location.SIGNATURE)].evidence is Evidence.NONE
    assert by[("S900000004", Location.ATTACHMENT_NAME)].evidence is Evidence.NONE
