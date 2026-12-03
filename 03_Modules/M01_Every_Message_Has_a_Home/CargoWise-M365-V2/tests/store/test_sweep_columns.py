"""C6 v1 (O30): the work item table finds what a sweep must look at by an index, on both databases.

`state` repeats the document's state; `sweep_at` is when a sweep looks at the item next: a wait at its deadline, a
review item at the review list's deadline, nothing else ever. The suite shares the SQL Server database across tests,
so each test asserts only on its own work items.
"""

import datetime as dt

from measure_support import DUE49, W49, client_wait, in_review, new, our_request, step

from emh.adapters.sql.state import WorkItemTable, sweep_at, sweep_key
from emh.adapters.sql.store import SqlStore
from emh.domain.facts import FactKind
from emh.domain.model import WorkItem

HOUR = dt.timedelta(hours=1)


def _ids(items: list[WorkItem], mine: set[str]) -> list[str]:
    return [i.workitem_id for i in items if i.workitem_id in mine]


def test_a_wait_is_due_at_its_deadline_and_nothing_else_is_swept(store: SqlStore) -> None:
    table = WorkItemTable(store)
    late = client_wait("cols-late", received=W49, due=W49 + HOUR)
    early = our_request("cols-early", received=W49, due=W49 + HOUR / 2)
    later = client_wait("cols-later", received=W49, due=W49 + 3 * HOUR)
    done = step(client_wait("cols-done", received=W49, due=W49 + HOUR), FactKind.ANSWERED_BY_PHONE, W49 + HOUR / 4)
    review = in_review("cols-review", received=W49, due=W49 + HOUR)
    fresh = new("cols-new", received=W49)
    for item in (late, early, later, done, review, fresh):
        table[item.workitem_id] = item
    mine = {i.workitem_id for i in (late, early, later, done, review, fresh)}
    assert sweep_at(done) is None and sweep_at(fresh) is None and sweep_at(review) == W49 + HOUR
    assert _ids(table.due(W49 + 2 * HOUR, 10_000), mine) == [early.workitem_id, late.workitem_id]  # earliest first
    assert _ids(table.due(W49 + 3 * HOUR, 10_000), mine) == [early.workitem_id, late.workitem_id, later.workitem_id]
    assert _ids(table.in_review(10_000), mine) == [review.workitem_id]


def test_a_rescheduled_wait_comes_back_at_its_new_time_and_a_cleared_one_never(store: SqlStore) -> None:
    table = WorkItemTable(store)
    one, two = (client_wait(f"cols-moved-{n}", received=W49, due=W49 + HOUR) for n in (1, 2))
    for item in (one, two):
        table[item.workitem_id] = item
    mine = {one.workitem_id, two.workitem_id}
    table.reschedule(one.workitem_id, W49 + 5 * HOUR)
    table.reschedule(two.workitem_id, None)
    assert _ids(table.due(W49 + 2 * HOUR, 10_000), mine) == []
    assert _ids(table.due(W49 + 5 * HOUR, 10_000), mine) == [one.workitem_id]
    for item in (one, two):  # EM22 G-F81: a save of the same wait, a second delivery say, keeps the sweep's progress
        table[item.workitem_id] = item
    assert _ids(table.due(W49 + 2 * HOUR, 10_000), mine) == []
    assert _ids(table.due(W49 + 5 * HOUR, 10_000), mine) == [one.workitem_id]
    later = step(two, FactKind.FIRST_SENT_REPLY, W49 + 2 * HOUR)  # another state: the sweep starts from the document
    table[two.workitem_id] = later
    assert sweep_key(later) is None and _ids(table.due(W49 + 9 * HOUR, 10_000), mine) == [one.workitem_id]


def test_old_waits_saved_again_do_not_crowd_out_a_newer_deadline(store: SqlStore) -> None:
    """EM22 G-F81: client waits moved on to their desk lead and then saved again by a delta round stay where the sweep
    put them, so a wait whose deadline just passed is inside the next batch."""
    table = WorkItemTable(store)
    old = [client_wait(f"cols-crowd-{n}", received=W49, due=W49 + HOUR) for n in range(5)]
    for item in old:
        table[item.workitem_id] = item
        table.reschedule(item.workitem_id, W49 + 30 * HOUR)
        table[item.workitem_id] = item
    fresh = our_request("cols-crowd-new", received=W49, due=W49 + 2 * HOUR)
    table[fresh.workitem_id] = fresh
    mine = {i.workitem_id for i in (*old, fresh)}
    assert _ids(table.due(W49 + 3 * HOUR, 10_000), mine) == [fresh.workitem_id]


def test_every_work_item_is_read_a_page_at_a_time_in_the_order_it_arrived(store: SqlStore) -> None:
    table = WorkItemTable(store)
    items = [new(f"cols-page-{n}", received=DUE49 + n * HOUR) for n in range(5)]
    for item in items:
        table[item.workitem_id] = item
    mine = {i.workitem_id for i in items}
    assert _ids(list(table.pages(size=2)), mine) == [i.workitem_id for i in items]
    assert _ids(list(table.pages()), mine) == [i.workitem_id for i in items]
