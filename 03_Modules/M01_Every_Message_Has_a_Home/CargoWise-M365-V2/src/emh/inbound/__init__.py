"""The receiving end, Track 2 (Design 2A, increment C2): capture, identity, parsing, references, intent, risk,
trust, owner, deadlines, follow-up, the quote cycle and draft proposals.

Everything here is pure or works through ports: no network, no file writes, no clock of its own. The Graph read
adapter lives in `emh.adapters`; effects (outbox, dispatcher, reconcile) belong to increment C3.
"""
