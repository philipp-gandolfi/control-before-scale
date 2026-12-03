"""Property tests of the receiving end with hypothesis (profile `ci`, Engineering Standard v2, section 3):

- quote separation: a reference only in the quote never links; the new part beats the quote; an unsplittable
  message never links
- identity: every sequence of duplicate and shuffled deliveries gives one work item per message and one effect
"""

import random

from hypothesis import example, given
from hypothesis import strategies as st
from mails import raw
from receiving import NOW, readmodel, receiver

from emh.domain.enums import JobResolution

JOBS = ["S900000010", "S900000011", "S900000012"]
HEADERS = {
    "en": "On Mon, Nov 30, 2026 at 8:00 AM John Doe (MODEL) <jd@kinward-model.example.org> wrote:",
    "es": "El lun, 30 nov 2026 a las 8:00, John Doe (MODEL) escribió:",
    "fr": "Le lun. 30 nov. 2026 à 08:00, John Doe (MODEL) a écrit :",
}
PREPARED = ["Am 30.11.2026 um 08:00 schrieb John Doe (MODEL):", "Em 30/11/2026 08:00, John Doe (MODEL) escreveu:"]
WORDS = st.sampled_from(["Hello", "any", "update", "please", "today", "thanks", "container", "status", "Hola", "merci", "?"])
PROSE = st.lists(WORDS, min_size=1, max_size=12).map(" ".join)
MODEL = readmodel()


def resolved(text: str, subject: str = "Re: shipment") -> tuple[JobResolution, str | None]:
    out = receiver(model=MODEL).receive(raw(text=text, subject=subject), "OCEAN-IMPORT-HOU01", "AAMkAGI2-001", NOW)
    return out.workitem.job_resolution, out.workitem.job


@given(new=PROSE, lang=st.sampled_from(sorted(HEADERS)), job=st.sampled_from(JOBS), prefix=st.sampled_from(["> ", ">> ", ""]))
@example(new="Any update?", lang="en", job="S900000010", prefix="> ")
def test_a_reference_only_in_the_quote_never_links(new: str, lang: str, job: str, prefix: str) -> None:
    resolution, linked = resolved(f"{new}\n\n{HEADERS[lang]}\n{prefix}Your job {job}, confirmed.")
    assert resolution is not JobResolution.RESOLVED and linked is None


@given(new_job=st.sampled_from(JOBS[:2]), quoted_job=st.sampled_from(JOBS), lang=st.sampled_from(sorted(HEADERS)), words=PROSE)
@example(new_job="S900000010", quoted_job="S900000010", lang="fr", words="merci")
def test_the_new_part_beats_the_quote(new_job: str, quoted_job: str, lang: str, words: str) -> None:
    resolution, linked = resolved(f"{words} {new_job}?\n\n{HEADERS[lang]}\n> About {quoted_job}.")
    assert linked in (None, new_job)  # the quoted job is never the link
    if quoted_job == new_job == "S900000010":  # the sender is a party of S900000010 only; S900000011 is high risk
        assert resolution is JobResolution.RESOLVED and linked == new_job


@given(job=st.sampled_from(JOBS), marker=st.sampled_from([*PREPARED, "----- Something else -----"]), words=PROSE)
@example(job="S900000010", marker=PREPARED[0], words="Hello")
def test_an_unsplittable_message_never_links(job: str, marker: str, words: str) -> None:
    resolution, linked = resolved(f"{words} {job}?\n\n{marker}\n> {job}")
    assert resolution is not JobResolution.RESOLVED and linked is None


@given(
    messages=st.integers(min_value=1, max_value=4),
    mailboxes=st.integers(min_value=1, max_value=5),
    repeats=st.integers(min_value=0, max_value=6),
    seed=st.integers(min_value=0, max_value=2**32 - 1),
)
@example(messages=1, mailboxes=5, repeats=6, seed=0)
def test_any_sequence_of_duplicate_and_shuffled_deliveries_gives_one_item_and_one_effect(
    messages: int, mailboxes: int, repeats: int, seed: int
) -> None:
    r = receiver(model=MODEL, mailboxes=5)
    boxes = ["OCEAN-IMPORT-HOU01", *[f"OCEAN-IMPORT-HOU0{k}" for k in range(2, 6)]][:mailboxes]
    events = [(m, b) for m in range(messages) for b in boxes]
    rng = random.Random(seed)
    events += [rng.choice(events) for _ in range(repeats)]  # duplicates of earlier deliveries
    rng.shuffle(events)
    drafts: set[str] = set()
    for m, b in events:
        data = raw(message_id=f"<seq-{m}@kelmora.example.net>", text=f"Where is S900000010? ({m})")
        out = r.receive(data, b, f"AAMkAGI2-{b}-{m}", NOW)
        if out.draft is not None:
            drafts.add(out.draft.row["key_hash"])
    assert len(r.items) == messages
    assert all(len(i.deliveries) == mailboxes for i in r.items.values())
    assert len(drafts) == min(messages, 3)  # one proposal per message, within the rate limit per sender and day
