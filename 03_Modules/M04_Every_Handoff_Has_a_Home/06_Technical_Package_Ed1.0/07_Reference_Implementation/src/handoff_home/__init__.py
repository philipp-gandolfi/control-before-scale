"""Every Handoff Has a Home: offline reference implementation (MODEL data only).

PROPOSAL. Runs offline with the Python standard library. Calls no network,
writes nothing to CargoWise and sends no message. Live connections,
entitlements and field mappings stay OPEN until Kinward Freight tests them at H0.
"""

from .canon import Canon
from .home import HandoffHome, IngestResult, IntakeResult, ReadbackResult
from .identity import OrderKey, evidence_id
from .normalize import NormalizationError, normalize_observation, normalize_order, parity_fields, parity_hash

__all__ = [
    "Canon",
    "HandoffHome",
    "IngestResult",
    "IntakeResult",
    "NormalizationError",
    "OrderKey",
    "ReadbackResult",
    "evidence_id",
    "normalize_observation",
    "normalize_order",
    "parity_fields",
    "parity_hash",
]

__version__ = "0.1.0-prework"
