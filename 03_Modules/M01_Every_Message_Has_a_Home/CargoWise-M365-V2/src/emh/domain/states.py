"""The allowed state transitions of a work item (Design 2A.10, the state diagram)."""

from emh.domain.enums import State

S = State
TRANSITIONS: frozenset[tuple[State, State]] = frozenset(
    {
        (S.NEW, S.ASSIGNED),
        (S.ASSIGNED, S.WAITING_ON_US),
        (S.ASSIGNED, S.WAITING_ON_THEM),
        (S.ASSIGNED, S.REVIEW),
        (S.ASSIGNED, S.NOISE),
        (S.WAITING_ON_US, S.ANSWERED),
        (S.ANSWERED, S.DONE),
        (S.WAITING_ON_THEM, S.WAITING_ON_THEM),
        (S.WAITING_ON_THEM, S.ANSWER_TO_REVIEW),
        (S.WAITING_ON_THEM, S.DONE),
        (S.WAITING_ON_THEM, S.ESCALATED),
        (S.ANSWER_TO_REVIEW, S.DONE),
        (S.ANSWER_TO_REVIEW, S.WAITING_ON_THEM),
        (S.ESCALATED, S.ANSWER_TO_REVIEW),
        (S.ESCALATED, S.DONE),
        (S.REVIEW, S.ASSIGNED),
        (S.REVIEW, S.DONE),
        (S.WAITING_ON_US, S.DONE),  # only by answered_by_phone (ENT25)
    }
)
# Transitions that only some facts may take. A client wait closes without a sent reply only by phone.
RESTRICTED: dict[tuple[State, State], frozenset[str]] = {(S.WAITING_ON_US, S.DONE): frozenset({"answered_by_phone"})}
TERMINAL = frozenset({S.DONE, S.NOISE})
