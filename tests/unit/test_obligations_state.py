from __future__ import annotations

import pytest

from senator_of_rome.core.time import Tick
from senator_of_rome.domain.obligations.state import (
    Obligation,
    ObligationsState,
    ObligationStatus,
)


def test_complete_marks_an_open_obligation_done_on_its_due_tick() -> None:
    state = ObligationsState(
        entries=(Obligation(id="ob_000001", kind="thank_senator", due_tick=Tick(3)),)
    )

    completed = state.complete("ob_000001", Tick(3))

    assert completed.id == "ob_000001"
    assert completed.status is ObligationStatus.DONE
    assert state.entries == (completed,)
    assert state.open_entries() == ()
    assert state.closed_entries() == (completed,)


def test_complete_rejects_expired_closed_and_unknown_obligations() -> None:
    state = ObligationsState(
        entries=(
            Obligation(id="ob_000001", kind="thank_senator", due_tick=Tick(4)),
            Obligation(
                id="ob_000002",
                kind="thank_senator",
                due_tick=Tick(4),
                status=ObligationStatus.CANCELLED,
            ),
        )
    )

    with pytest.raises(ValueError, match="not open"):
        state.complete("ob_000002", Tick(0))
    with pytest.raises(KeyError):
        state.complete("ob_000099", Tick(0))
    with pytest.raises(ValueError, match="expired"):
        state.complete("ob_000001", Tick(5))
    assert state.entries[0].status is ObligationStatus.OPEN


def test_open_and_closed_entries_keep_their_original_order() -> None:
    open_first = Obligation(id="ob_000001", kind="a", due_tick=Tick(1))
    done = Obligation(
        id="ob_000002",
        kind="b",
        due_tick=Tick(2),
        status=ObligationStatus.DONE,
    )
    open_second = Obligation(id="ob_000003", kind="c", due_tick=Tick(3))
    expired = Obligation(
        id="ob_000004",
        kind="d",
        due_tick=Tick(4),
        status=ObligationStatus.EXPIRED,
    )
    state = ObligationsState(entries=(open_first, done, open_second, expired))

    assert state.open_entries() == (open_first, open_second)
    assert state.closed_entries() == (done, expired)
    assert state.obligation("ob_000003") == open_second


def test_complete_keeps_due_tick_and_kind() -> None:
    state = ObligationsState(
        entries=(Obligation(id="ob_000001", kind="attend_senate", due_tick=Tick(7)),)
    )

    completed = state.complete("ob_000001", Tick(1))

    assert completed.kind == "attend_senate"
    assert completed.due_tick == Tick(7)
