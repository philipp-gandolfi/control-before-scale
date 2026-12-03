"""Client tiers A to E by Pareto share (ENT26, Design 2B.1, Blueprint v3 section 3).

A client's tier follows the share of the desk's volume that all larger clients hold together: below 50 percent A,
below 80 B, below 95 C, below 99 D, otherwise E. So A and B together always bring at least 80 percent of the volume.
Clients with equal volume share a tier, the largest client is always A, and a client without volume is E. A desk
without any volume has only E clients until the desk lead sets tiers. The thresholds are data in the template; the
desk lead's overrides sit on top, each with a reason, until he lifts them. Arithmetic is exact (fractions).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise

from emh.domain.enums import ClientTier
from emh.domain.errors import DomainError

DEFAULT_THRESHOLDS: tuple[float, ...] = (0.50, 0.80, 0.95, 0.99)
ORDER: tuple[ClientTier, ...] = tuple(ClientTier)


def check_thresholds(thresholds: Sequence[float]) -> tuple[Fraction, ...]:
    """Four rising shares strictly between 0 and 1, as exact fractions of their decimal text."""
    if len(thresholds) != len(ORDER) - 1:
        raise DomainError("tier.thresholds", "four thresholds for five tiers")
    th = tuple(Fraction(str(x)) for x in thresholds)
    if not all(0 < x < 1 for x in th) or any(b <= a for a, b in pairwise(th)):
        raise DomainError("tier.thresholds", "thresholds must rise strictly between 0 and 1")
    return th


def assign_tiers(volumes: Mapping[str, int | float], thresholds: Sequence[float] = DEFAULT_THRESHOLDS) -> dict[str, ClientTier]:
    """Tier per client code, from the client's volume over the window (jobs, TEU or gross profit)."""
    th = check_thresholds(thresholds)
    exact = {code: Fraction(v) for code, v in volumes.items()}
    if any(v < 0 for v in exact.values()):
        raise DomainError("tier.volume", "a volume cannot be negative")
    total = sum(exact.values(), Fraction(0))
    if total == 0:
        return dict.fromkeys(volumes, ClientTier.E)
    larger: dict[Fraction, Fraction] = {}
    running = Fraction(0)
    for v in sorted(set(exact.values()), reverse=True):
        larger[v] = running
        running += v * sum(1 for x in exact.values() if x == v)
    tiers: dict[str, ClientTier] = {}
    for code, v in exact.items():
        share = larger[v] / total
        tiers[code] = next((ORDER[i] for i, t in enumerate(th) if share < t), ClientTier.E)
    return tiers


@dataclass(frozen=True, slots=True)
class Override:
    tier: ClientTier
    reason: str

    def __post_init__(self) -> None:
        if not self.reason.strip():
            raise DomainError("tier.override", "an override needs a reason")


def apply_overrides(tiers: Mapping[str, ClientTier], overrides: Mapping[str, Override]) -> dict[str, ClientTier]:
    """The desk lead's overrides win until he lifts them; an override for an unknown client is refused."""
    unknown = sorted(set(overrides) - set(tiers))
    if unknown:
        raise DomainError("tier.override", f"no such client on the desk: {', '.join(unknown)}")
    return {code: overrides[code].tier if code in overrides else tier for code, tier in tiers.items()}


def folder_prefixes(volumes: Mapping[str, int | float], tiers: Mapping[str, ClientTier]) -> dict[str, str]:
    """`{tier}{rank}` for the folder name: the place within the tier by volume, ties by client code (A1, A2, B1)."""
    if set(volumes) != set(tiers):
        raise DomainError("tier.prefix", "volumes and tiers must name the same clients")
    out: dict[str, str] = {}
    for tier in ORDER:
        members = sorted((c for c in tiers if tiers[c] is tier), key=lambda c: (-Fraction(volumes[c]), c))
        out.update({code: f"{tier.value}{i}" for i, code in enumerate(members, start=1)})
    return out
