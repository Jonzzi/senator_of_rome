from __future__ import annotations

from senator_of_rome.application.commands import (
    AnswerMessage,
    ArchiveMessage,
    CompleteObligation,
    ReadMessage,
    WriteWill,
)
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.resolvers.information import (
    deliver_due,
    schedule_message,
)
from senator_of_rome.application.resolvers.succession import apply_death
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.domain.time.turn import Phase


def _deliver_report(session: GameSession, registry: ContentRegistry) -> str:
    actor = session.state.dynasty.active_character_id
    message = schedule_message(
        session.state,
        registry.message_definition("test_harvest_report"),
        recipient=actor,
        delay_ticks=0,
    )
    deliver_due(
        session.state,
        actor_id=actor,
        tick=session.state.tick,
        rules=registry.information_rules,
    )
    return message.id


def test_player_view_contains_only_localized_player_data(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    view = session.player_view()

    assert view.campaign_id.startswith("campaign_")
    assert view.player_name == registry.text("character.test_char_manius.name")
    assert view.life_stage_name == registry.text("life_stage.full.name")
    assert view.player_age == 40
    assert view.gens_name == registry.text("gens.test_gens_valeria.name")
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


def test_dynasty_options_are_localized_for_the_selection_screen(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=7)

    options = session.dynasty_options()

    assert [option.id for option in options] == [
        "test_gens_valeria",
        "test_gens_cornelia",
    ]
    valeria = options[0]
    assert valeria.name == registry.text("gens.test_gens_valeria.name")
    assert valeria.law_name == registry.text("law.agnatic_primogeniture.name")
    assert valeria.default_character_id == "test_char_manius"
    assert valeria.characters[0].id == "test_char_manius"
    manius = valeria.characters[0]
    assert manius.name == registry.text("character.test_char_manius.name")
    assert manius.age_label == "40 лет"
    assert manius.stage_name == registry.text("life_stage.full.name")
    assert manius.sex == registry.text("sex.male")
    assert manius.is_default
    assert sum(character.is_default for character in valeria.characters) == 1
    assert all(character.age_label for option in options for character in option.characters)


def test_family_view_lists_localized_members_and_heirs(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)

    view = session.player_view()
    members = {member.id: member for member in view.family}

    assert set(members) == {
        "test_char_valerius_pater",
        "test_char_manius",
        "test_char_servius",
        "test_char_lucius",
        "test_char_marcus",
        "test_char_gaius",
        "test_char_quintus",
    }
    manius = members["test_char_manius"]
    assert manius.is_active
    assert manius.name == registry.text("character.test_char_manius.name")
    assert manius.age_label == "40 лет"
    assert manius.sex == registry.text("sex.male")
    assert manius.alive
    assert manius.traits == (registry.text("trait.test_trait_cautious.name"),)
    assert manius.father_name == registry.text("character.test_char_valerius_pater.name")
    assert manius.mother_name is None
    assert manius.status_name == registry.text("character.status.senator")
    assert not manius.is_head_of_gens
    assert manius.office_name is None
    assert manius.former_offices == ()
    assert manius.epithets == ()
    assert manius.death_age_label is None
    assert [stat.id for stat in manius.stats] == [
        "virtus",
        "prudentia",
        "gratia",
        "astutia",
        "fama",
        "pietas",
    ]
    assert manius.stats[0].name == registry.text("ui.stat.virtus")
    assert manius.stats[0].value == registry.text("ui.stat.level.3.feminine")
    assert manius.stats[2].value == registry.text("ui.stat.level.3.neuter")
    assert members["test_char_valerius_pater"].is_head_of_gens
    assert not members["test_char_gaius"].is_active

    heir_ids = {option.id for option in view.heir_options}
    assert "test_char_manius" not in heir_ids
    assert heir_ids == {
        "test_char_valerius_pater",
        "test_char_servius",
        "test_char_lucius",
        "test_char_marcus",
        "test_char_gaius",
        "test_char_quintus",
    }
    assert view.will is None


def test_family_view_reflects_a_will_and_an_archived_letter(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    assert session.execute(WriteWill("test_char_gaius")).accepted
    message_id = _deliver_report(session, registry)
    assert session.execute(ArchiveMessage(message_id)).accepted

    view = session.player_view()

    assert view.will is not None
    assert view.will.heir_name == registry.text("character.test_char_gaius.name")
    assert view.will.enabled
    letter = next(
        entry for entry in view.archive if entry.kind_name == registry.text("archive.letter.title")
    )
    assert registry.text("message.test_harvest_report.text") in letter.text
    assert letter.date_label
    assert any(entry.kind_name == registry.text("archive.will.title") for entry in view.archive)


def test_family_view_marks_dead_relatives(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    apply_death(
        session.state,
        "test_char_servius",
        tick=session.state.tick,
        content=registry,
        succession_rules=registry.dynasty_rules.succession,
    )

    view = session.player_view()
    members = {member.id: member for member in view.family}

    assert not members["test_char_servius"].alive
    assert members["test_char_servius"].death_age_label is not None
    assert "test_char_servius" not in {option.id for option in view.heir_options}
    assert "test_char_servius" in {member.id for member in view.family}


def test_view_reports_the_reason_for_gens_extinction(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    state = session.state
    active = state.dynasty.active_character_id
    for character in list(state.dynasty.characters.values()):
        if character.alive and character.id != active:
            state.dynasty.mark_dead(character.id, state.tick)
    apply_death(
        state,
        active,
        tick=state.tick,
        content=registry,
        succession_rules=registry.dynasty_rules.succession,
    )

    view = session.player_view()

    assert view.campaign_finished
    assert view.endgame_reason == registry.text("ui.finished.reason_gens_extinct")
    assert not view.can_advance_phase
    assert not view.can_end_turn


def test_view_renders_stats_reputation_obligations_and_chronicle(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    message_id = _deliver_report(session, registry)
    assert session.execute(ReadMessage(message_id)).accepted
    assert session.execute(AnswerMessage(message_id, "thanks")).accepted
    assert session.execute(CompleteObligation("ob_000001")).accepted

    view = session.player_view()

    assert view.player_id == session.state.dynasty.active_character_id
    assert view.social_class_name == registry.text("social_class.patrician")
    assert [reputation.group for reputation in view.gens_reputation] == [
        registry.text("ui.reputation.plebs"),
        registry.text("ui.reputation.senate"),
        registry.text("ui.reputation.army"),
        registry.text("ui.reputation.priests"),
    ]
    assert all(reputation.value for reputation in view.gens_reputation)

    assert len(view.obligations) == 1
    obligation = view.obligations[0]
    assert obligation.id == "ob_000001"
    assert obligation.kind_name == registry.text("obligation.kind.thank_test_senator")
    assert obligation.status_name == registry.text("obligation.status.done")
    assert not obligation.is_open
    assert not obligation.can_complete

    assert len(view.chronicle) == 1
    assert view.chronicle[0].text == registry.text("chronicle.obligation_fulfilled").format(
        obligation=registry.text("obligation.kind.thank_test_senator")
    )
    assert view.chronicle[0].date_label
