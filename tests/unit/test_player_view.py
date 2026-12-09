from __future__ import annotations

from senator_of_rome.application.game_session import GameSession
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.domain.time.turn import Phase


def test_player_view_contains_only_localized_player_data(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    view = session.player_view()

    assert view.campaign_id.startswith("campaign_")
    assert view.player_name == "Сенатор"
    assert view.life_stage_name == "Сенатор"
    assert view.date.year == 300
    assert view.date.era == "до н.э."
    assert view.date.month == "Январь"
    assert view.date.half == "первая половина"
    assert "Январь" in view.date.label
    assert "300" in view.date.label
    assert view.turn_index == 0
    assert view.phase_name == "Письма"
    assert view.ap_remaining == 3
    assert view.ap_total == 3
    assert view.turn_label == "Ход"
    assert view.ap_label == "ОД"
    assert not view.campaign_finished
    assert view.can_advance_phase
    assert view.can_end_turn

    assert view.map.title == "Карта"
    assert len(view.map.provinces) == 61
    latium = next(province for province in view.map.provinces if province.id == "latium")
    assert latium.owner_name == "Рим"
    assert view.map.legend_notes[0].kind == "owner"


def test_view_uses_knowledge_not_objective_world_state(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    session.state.world.controllers["latium"] = "carthage"

    view = session.player_view()
    latium = next(province for province in view.map.provinces if province.id == "latium")
    assert latium.owner_name == "Рим"
    assert latium.owner_color == "#9e3a3a"


def test_view_reports_a_finished_campaign(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    last_tick = registry.calendar_info.calendar.last_tick
    session.state.tick = last_tick
    session.state.endgame.finish(last_tick)
    session.state.turn.finished = True

    view = session.player_view()

    assert view.campaign_finished
    assert not view.can_advance_phase
    assert not view.can_end_turn
    assert view.date.year == 100
    assert view.date.era == "н.э."


def test_personal_phase_blocks_advance_but_not_end_turn(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    session.state.turn.phase = Phase.PERSONAL

    view = session.player_view()

    assert not view.can_advance_phase
    assert view.can_end_turn
