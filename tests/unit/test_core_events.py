from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

import pytest

from senator_of_rome.core.events import DomainEvent
from senator_of_rome.core.time import Tick


@dataclass(frozen=True, slots=True)
class TickAdvanced(DomainEvent):
    event_type: ClassVar[str] = "tick_advanced"
    from_tick: Tick
    to_tick: Tick


def test_domain_event_subclass_serializes_all_fields() -> None:
    event = TickAdvanced(tick=Tick(10), from_tick=Tick(9), to_tick=Tick(10))
    assert event.event_type == "tick_advanced"
    assert event.to_dict() == {
        "event_type": "tick_advanced",
        "tick": 10,
        "from_tick": 9,
        "to_tick": 10,
    }


def test_domain_event_rejects_invalid_ticks() -> None:
    with pytest.raises(ValueError):
        TickAdvanced(tick=Tick(-1), from_tick=Tick(0), to_tick=Tick(0))
    with pytest.raises(TypeError):
        TickAdvanced(tick=True, from_tick=Tick(0), to_tick=Tick(0))  # type: ignore[arg-type]
