"""Who Decides Next? Reference implementation of the freight operating standard.

MODEL data only. The package shows, offline and with one test command, that the
rules of the proposed standard hold together: one owner per shipment, a deputy
under its own limit, a handover on a clock, evidence before a customer fact,
one operational voice and an invoice released one event at a time by Finance.

Nothing here connects to CargoWise, Microsoft 365 or any Kinward Freight system.
"""

__all__ = ["__version__"]
__version__ = "1.0.0"
