from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from senator_of_rome.application.campaign_factory import create_campaign
from senator_of_rome.application.commands import (
    AdvancePhase,
    Command,
    CommandBus,
    CommandOutcome,
    EndTurn,
)
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.rng import RngService
from senator_of_rome.domain.time.turn import Phase


@dataclass(frozen=True, slots=True)
class Mystery(Command):
    command_type: ClassVar[str] = "mystery"

    def to_payload(self) -> dict[str, object]:
        return {}


@dataclass(frozen=True, slots=True)
class Explode(Command):
    command_type: ClassVar[str] = "explode"

    def to_payload(self) -> dict[str, object]:
        return {}


class ExplodingHandler:
    command_type: type[Command] = Explode

    def __init__(self) -> None:
        self.calls = 0

    def handle(self, state, command: Command) -> CommandOutcome:  # type: ignore[no-untyped-def]
        self.calls += 1
        raise RuntimeError("boom")


def test_advance_phase_command_updates_view_and_journal(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    before = session.state_hash()

    result = session.execute(AdvancePhase())

    assert result.accepted
    assert result.error is None
    assert result.view.phase is Phase.ECONOMY
    assert result.view.phase_name == "Деньги"
    assert len(session.journal) == 1
    entry = session.journal[0]
    assert entry.sequence == 1
    assert entry.command_type == "advance_phase"
    assert entry.payload == {}
    assert entry.turn == 0
    assert entry.tick == 0
    assert entry.actor_id == session.state.dynasty.active_character_id
    assert entry.state_hash_before == before
    assert entry.state_hash_after == session.state_hash()
    assert entry.state_hash_before != entry.state_hash_after


def test_advance_phase_from_personal_is_rejected_without_mutation(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    for _ in range(4):
        assert session.execute(AdvancePhase()).accepted
    assert session.state.turn.phase is Phase.PERSONAL
    before = session.state_hash()
    journal_length = len(session.journal)

    result = session.execute(AdvancePhase())

    assert not result.accepted
    assert result.error is not None
    assert result.error.code == "personal_phase_last"
    assert result.error.localization_key == "command.error.personal_phase_last"
    assert result.view.phase is Phase.PERSONAL
    assert session.state_hash() == before
    assert len(session.journal) == journal_length


def test_end_turn_command_advances_the_clock_and_requests_autosave(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    before = session.state.tick

    result = session.execute(EndTurn())

    assert result.accepted
    assert result.autosave
    assert result.view.turn_index == 1
    assert result.view.phase is Phase.LETTERS
    assert session.state.tick == before + 1
    assert session.state.turn.ap_remaining == session.state.turn.ap_total
    entry = session.journal[-1]
    assert entry.command_type == "end_turn"
    assert entry.turn == 1
    assert entry.tick == 1


def test_unknown_command_is_rejected_without_mutation(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    before = session.state_hash()

    result = session.execute(Mystery())

    assert not result.accepted
    assert result.error is not None
    assert result.error.code == "unknown_command"
    assert session.state_hash() == before
    assert session.journal == ()
    assert not session.broken


def test_unexpected_handler_failure_breaks_the_session(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)
    handler = ExplodingHandler()
    bus = CommandBus(registry, RngService(7), (handler,))

    first = bus.execute(state, Explode())
    second = bus.execute(state, Explode())

    assert not first.accepted
    assert first.error is not None
    assert first.error.code == "command_internal"
    assert bus.broken
    assert handler.calls == 1
    assert not second.accepted
    assert second.error is not None
    assert second.error.code == "session_broken"
    assert bus.journal == ()


def test_end_turn_after_the_campaign_is_finished_is_rejected(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    last_tick = registry.calendar_info.calendar.last_tick
    session.state.tick = last_tick
    session.state.turn.span_ticks = 1

    first = session.execute(EndTurn())
    second = session.execute(EndTurn())

    assert first.accepted
    assert first.view.campaign_finished
    assert not second.accepted
    assert second.error is not None
    assert second.error.code == "campaign_finished"
    assert second.view.campaign_finished
    assert len(session.journal) == 1
