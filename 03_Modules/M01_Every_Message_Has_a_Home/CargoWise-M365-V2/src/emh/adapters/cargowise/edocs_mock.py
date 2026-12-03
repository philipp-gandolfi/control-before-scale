"""SIMULATION of the eDocs read port (ENT2, EM08-58, EM08-Q13): a job's documents in the shared fake world.

WiseTech has not confirmed an interface to list, attach, hash, token and reverse documents at a job; until it does,
this mock stands in for it, marked `SIMULATION`, and a test fails if the mark is missing. It reads the world that
the eDocs fake target writes, so a filed document is seen by the next proposal.
"""

from emh.adapters.fakes.targets import FakeWorld
from emh.ports.docs import SIMULATION, FiledDocument


class EdocsMock:
    simulation = SIMULATION

    def __init__(self, world: FakeWorld) -> None:
        self._world = world

    def documents(self, job: str) -> tuple[FiledDocument, ...]:
        rows = self._world.db.execute(
            "SELECT hash, record_type, token FROM document WHERE job = ? ORDER BY id", (job,)
        ).fetchall()
        return tuple(FiledDocument(str(r[0]), str(r[1]), None if r[2] is None else str(r[2])) for r in rows)
