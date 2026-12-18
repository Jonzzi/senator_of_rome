from __future__ import annotations

from dataclasses import replace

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
from senator_of_rome.core.ids import CharacterId, GensId
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.dynasty.birth import BirthDate
from senator_of_rome.domain.dynasty.character import (
    Character,
    CharacterStatus,
    Sex,
)
from senator_of_rome.domain.dynasty.marriage import MarriageStatus
from senator_of_rome.domain.endgame.chronicle import ChronicleEntry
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


def test_canonical_family_view_shows_spouses_and_procedural_names(
    canonical_registry: ContentRegistry,
) -> None:
    session = GameSession.new(canonical_registry, campaign_seed=7)
    state = session.state
    fallback = Character(
        id=CharacterId("char_procedural_fallback"),
        gens_id=GensId("gens_claudia"),
        birth=BirthDate(year=-320, month=1, half=0),
        sex=Sex.MALE,
        status=CharacterStatus.EQUESTRIAN,
        name_key="name.gens_claudia.male.missing",
    )
    state.dynasty.add_character(fallback)

    view = session.player_view()
    members = {member.id: member for member in view.family}

    appius = members["char_appius_claudius_caecus"]
    fabia_view = members["char_fabia_claudia"]
    assert appius.spouse_name == canonical_registry.text("character.char_fabia_claudia.name")
    assert fabia_view.spouse_name == canonical_registry.text(
        "character.char_appius_claudius_caecus.name"
    )
    assert fabia_view.status_name == canonical_registry.text("character.status.wife")
    assert fabia_view.spouse_name is not None
    assert members["char_procedural_fallback"].name == "char_procedural_fallback"


def test_procedural_character_with_name_key_is_rendered_from_localization(
    canonical_registry: ContentRegistry,
) -> None:
    session = GameSession.new(canonical_registry, campaign_seed=7)
    state = session.state
    fabia = state.dynasty.character("char_fabia_claudia")
    state.dynasty.replace_character(replace(fabia, name_key="name.gens_claudia.female.prima"))

    view = session.player_view()
    members = {member.id: member for member in view.family}

    assert members["char_fabia_claudia"].name == canonical_registry.text(
        "name.gens_claudia.female.prima"
    )
    assert members["char_appius_claudius_caecus"].spouse_name == canonical_registry.text(
        "name.gens_claudia.female.prima"
    )


def test_inactive_gens_death_is_hidden_from_the_active_chronicle(
    canonical_registry: ContentRegistry,
) -> None:
    session = GameSession.new(canonical_registry, campaign_seed=7)
    state = session.state
    facts_before = len(state.information.facts)
    messages_before = len(state.information.messages)

    apply_death(
        state,
        "char_lucius_cornelius_scipio_barbatus",
        tick=state.tick,
        content=canonical_registry,
        succession_rules=canonical_registry.dynasty_rules.succession,
    )

    dynasty = state.dynasty
    assert len(state.information.facts) == facts_before
    assert len(state.information.messages) == messages_before
    assert all(fact.kind != "character_died" for fact in state.information.facts.values())
    assert all(message.kind != "kin_death_notice" for message in state.information.messages)
    assert len(state.chronicle.entries) == 1
    entry = state.chronicle.entries[0]
    assert entry.event_type == "character_died"
    assert entry.data.get("gens_id") == "gens_cornelia"

    marriage = next(
        item
        for item in dynasty.marriages.values()
        if item.husband_id == "char_lucius_cornelius_scipio_barbatus"
    )
    assert marriage.status is MarriageStatus.WIDOWED
    assert marriage.end_tick == state.tick
    assert dynasty.character("char_lucius_cornelius_scipio_barbatus").spouse_id is None
    widow = dynasty.character("char_aemilia_cornelia")
    assert widow.status is CharacterStatus.WIDOW
    assert widow.spouse_id is None
    assert not dynasty.character("char_lucius_cornelius_scipio_barbatus").head_of_gens
    heads = [member.id for member in dynasty.members_of("gens_cornelia") if member.head_of_gens]
    assert heads == ["char_gnaeus_cornelius"]
    assert heads[0] != "char_lucius_cornelius_scipio_barbatus"

    view = session.player_view()
    assert view.chronicle == ()


def test_active_death_shows_the_widow_and_succession_in_the_family_view(
    canonical_registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        canonical_registry,
        campaign_seed=7,
        dynasty_id="gens_cornelia",
        character_id="char_lucius_cornelius_scipio_barbatus",
    )
    state = session.state

    apply_death(
        state,
        "char_lucius_cornelius_scipio_barbatus",
        tick=state.tick,
        content=canonical_registry,
        succession_rules=canonical_registry.dynasty_rules.succession,
    )

    assert state.dynasty.active_character_id == "char_publius_cornelius"
    dynasty = state.dynasty
    marriage = next(
        item for item in dynasty.marriages.values() if item.wife_id == "char_aemilia_cornelia"
    )
    assert marriage.status is MarriageStatus.WIDOWED
    assert dynasty.character("char_aemilia_cornelia").status is CharacterStatus.WIDOW

    view = session.player_view()
    members = {member.id: member for member in view.family}
    widow = members["char_aemilia_cornelia"]
    assert widow.status_name == canonical_registry.text("character.status.widow")
    assert widow.spouse_name is None
    assert members["char_lucius_cornelius_scipio_barbatus"].spouse_name is None
    assert not members["char_lucius_cornelius_scipio_barbatus"].alive

    death_text = canonical_registry.text("chronicle.character_died").format(
        character=canonical_registry.text("character.char_lucius_cornelius_scipio_barbatus.name")
    )
    succession_text = canonical_registry.text("chronicle.succession").format(
        heir=canonical_registry.text("character.char_publius_cornelius.name"),
        deceased=canonical_registry.text("character.char_lucius_cornelius_scipio_barbatus.name"),
    )
    assert [entry.text for entry in view.chronicle] == [succession_text, death_text]


def test_chronicle_filters_by_active_gens_before_applying_the_limit(
    canonical_registry: ContentRegistry,
) -> None:
    session = GameSession.new(canonical_registry, campaign_seed=7)
    state = session.state
    character_ids = sorted(state.dynasty.characters)
    active_ids = character_ids[:21]
    foreign_id = character_ids[-1]
    birth_template = canonical_registry.text("chronicle.birth")

    def birth_text(character_id: str) -> str:
        return birth_template.format(
            character=canonical_registry.text(f"character.{character_id}.name")
        )

    for index in range(5):
        state.chronicle.add(
            ChronicleEntry(
                tick=Tick(index),
                event_type="birth",
                summary_key="chronicle.birth",
                data={
                    "character_id": foreign_id,
                    "gens_id": "gens_cornelia",
                },
            )
        )
    for offset, character_id in enumerate(active_ids):
        state.chronicle.add(
            ChronicleEntry(
                tick=Tick(5 + offset),
                event_type="birth",
                summary_key="chronicle.birth",
                data={
                    "character_id": character_id,
                    "gens_id": "gens_claudia",
                },
            )
        )
    state.chronicle.add(
        ChronicleEntry(
            tick=Tick(26),
            event_type="law_changed",
            summary_key="chronicle.law_changed",
            data={"legacy": True},
        )
    )
    for index in range(5):
        state.chronicle.add(
            ChronicleEntry(
                tick=Tick(27 + index),
                event_type="birth",
                summary_key="chronicle.birth",
                data={
                    "character_id": foreign_id,
                    "gens_id": "gens_cornelia",
                },
            )
        )

    view = session.player_view()
    texts = [entry.text for entry in view.chronicle]

    assert len(texts) == 20
    assert texts[0] == canonical_registry.text("chronicle.law_changed")
    assert texts[1:] == [birth_text(character_id) for character_id in reversed(active_ids[2:])]
    assert birth_text(foreign_id) not in texts
    assert birth_text(active_ids[0]) not in texts
    assert birth_text(active_ids[1]) not in texts


def test_chronicle_renders_localized_births_and_marriages(
    canonical_registry: ContentRegistry,
) -> None:
    session = GameSession.new(canonical_registry, campaign_seed=7)
    state = session.state
    baby = Character(
        id=CharacterId("char_baby_view"),
        gens_id=GensId("gens_claudia"),
        birth=BirthDate(year=-300, month=1, half=0),
        sex=Sex.FEMALE,
        status=CharacterStatus.CHILD,
        mother_id=CharacterId("char_fabia_claudia"),
        father_id=CharacterId("char_appius_claudius_caecus"),
        name_key="name.gens_claudia.female.prima",
    )
    state.dynasty.add_character(baby)
    state.chronicle.add(
        ChronicleEntry(
            tick=Tick(0),
            event_type="birth",
            summary_key="chronicle.birth",
            data={
                "character_id": "char_baby_view",
                "gens_id": "gens_claudia",
                "mother_id": "char_fabia_claudia",
                "father_id": "char_appius_claudius_caecus",
            },
        )
    )
    state.chronicle.add(
        ChronicleEntry(
            tick=Tick(0),
            event_type="marriage",
            summary_key="chronicle.marriage",
            data={
                "marriage_id": "marriage_2",
                "gens_id": "gens_claudia",
                "husband_id": "char_appius_claudius_caecus",
                "wife_id": "char_fabia_claudia",
            },
        )
    )

    view = session.player_view()

    expected_birth = canonical_registry.text("chronicle.birth").format(
        character=canonical_registry.text("name.gens_claudia.female.prima")
    )
    expected_marriage = canonical_registry.text("chronicle.marriage").format(
        husband=canonical_registry.text("character.char_appius_claudius_caecus.name"),
        wife=canonical_registry.text("character.char_fabia_claudia.name"),
    )
    assert [entry.text for entry in view.chronicle] == [expected_marriage, expected_birth]
