"""Leases and fencing (Design 3.4, 3.6): a lease carries a monotonic generation; the clocks obey one inequality.

The generation of a row only grows: a claim and a take-over each write the next one, and every later write names the
generation it holds. A late predecessor therefore cannot start a new call or finish a row it no longer holds.
"""

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass

from emh.domain.enums import Effect
from emh.ports.effects import EffectTarget


@dataclass(frozen=True, slots=True)
class LeasePolicy:
    lease_seconds: float
    skew_seconds: float = 2.0  # how far two dispatchers' clocks may differ (Design 3.6, EM14 G-F18)

    def __post_init__(self) -> None:
        if not self.lease_seconds > 0:
            raise ValueError("a lease lasts a positive time")
        if not self.skew_seconds >= 0:
            raise ValueError("a clock skew is never negative")

    def until(self, at: dt.datetime) -> dt.datetime:
        return at + dt.timedelta(seconds=self.lease_seconds)

    def check(self, targets: Mapping[Effect, EffectTarget]) -> None:
        """One lease holds what one generation may do (Design 3.6, EM14 G-F18): the first call, the visibility wait,
        the reconcile read and the second call, each bounded by the target's call timeout, plus the clock skew."""
        for effect, target in targets.items():
            needed = target.visibility_seconds + 3 * target.call_timeout_seconds + self.skew_seconds
            if not needed < self.lease_seconds:
                raise ValueError(
                    f"{effect.value}: the visibility wait, three call timeouts and the clock skew ({needed:g} s) "
                    "are not below the lease"
                )


def next_generation(fence: int) -> int:
    if fence < 0:
        raise ValueError("a generation is never negative")
    return fence + 1
