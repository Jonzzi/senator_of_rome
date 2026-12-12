from __future__ import annotations

from pathlib import Path

import pygame

from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.resolvers.information import (
    deliver_due,
    schedule_message,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository
from senator_of_rome.presentation.pygame_ui.app import PygameApp
from senator_of_rome.presentation.pygame_ui.fonts import load_fonts
from senator_of_rome.presentation.pygame_ui.theme import SCREEN_HEIGHT, SCREEN_WIDTH

NOW_MS = 1000


def _repository(tmp_path: Path, registry: ContentRegistry) -> JsonSaveRepository:
    return JsonSaveRepository(
        tmp_path,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
    )


def _app(
    session: GameSession,
    registry: ContentRegistry,
    *,
    next_seed: int | None = 11,
) -> PygameApp:
    return PygameApp(
        session=session,
        text=registry,
        generate_seed=lambda: 29,
        next_seed=next_seed,
        fonts=load_fonts(),
        clock=lambda: NOW_MS,
    )


def _surface() -> pygame.Surface:
    return pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))


def _key_event(key: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, key=key)


def _click_event(position: tuple[int, int]) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position)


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


def test_start_screen_renders(tmp_path: Path, registry: ContentRegistry) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)
    surface = _surface()

    app.render(surface)

    assert surface.get_at((5, 5))[:3] != (0, 0, 0)


def test_new_campaign_autosaves_and_opens_the_map(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = _repository(tmp_path, registry)
    session = GameSession.new(registry, campaign_seed=3, saves=repository)
    app = _app(session, registry)

    app.new_campaign()

    assert app.view.turn_index == 0
    assert app.view.phase_name == registry.text("phase.letters.name")
    assert repository.has_any_save()
    assert repository.load_newest().state.turn.index == 0
    app.render(_surface())


def test_space_advances_phase_and_enter_ends_turn(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)
    app.new_campaign()

    app.handle_event(_key_event(pygame.K_SPACE))

    assert app.view.phase_name == registry.text("phase.economy.name")

    app.handle_event(_key_event(pygame.K_RETURN))

    assert app.view.turn_index == 1
    assert app.view.phase_name == registry.text("phase.letters.name")


def test_escape_pauses_the_map(tmp_path: Path, registry: ContentRegistry) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)
    app.new_campaign()

    app.handle_event(_key_event(pygame.K_ESCAPE))
    app.handle_event(_key_event(pygame.K_SPACE))

    assert app.view.phase_name == registry.text("phase.letters.name")
    app.render(_surface())

    app.handle_event(_key_event(pygame.K_ESCAPE))
    app.handle_event(_key_event(pygame.K_SPACE))

    assert app.view.phase_name == registry.text("phase.economy.name")


def test_hovering_a_province_renders_a_tooltip(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)
    app.new_campaign()
    province = next(row for row in app.view.map.provinces if row.label_position[1] > 120)

    app.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=province.label_position))

    app.render(_surface())


def test_quicksave_and_quickload_restore_the_campaign(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)
    app.new_campaign()
    app.advance_phase()
    app.quicksave()

    app.end_turn()
    assert app.view.turn_index == 1

    app.quickload()

    assert app.view.turn_index == 0
    assert app.view.phase_name == registry.text("phase.economy.name")


def test_continue_loads_the_newest_save(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    repository = _repository(tmp_path, registry)
    saved = GameSession.new(registry, campaign_seed=3, saves=repository)
    saved.state.turn.index = 4
    saved.quicksave()

    current = GameSession.new(registry, campaign_seed=9, saves=repository)
    app = _app(current, registry, next_seed=None)
    assert app.can_continue

    app.continue_campaign()

    assert app.view.turn_index == 4
    app.render(_surface())


def test_missing_quicksave_is_reported_without_crashing(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)

    app.quickload()

    app.render(_surface())


def test_finished_campaign_draws_the_final_overlay(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)
    app.new_campaign()
    session.state.tick = 9598

    app.end_turn()
    app.end_turn()

    assert app.view.campaign_finished
    assert app.view.endgame_reason == registry.text("ui.finished.reason_campaign_end")
    surface = _surface()
    app.render(surface)
    assert surface.get_at((SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2))[:3] != (22, 35, 47)


def test_desk_opens_with_l_renders_and_returns_with_escape(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)
    app.new_campaign()
    app.write_letter("test_ask_harvest")
    app.end_turn()
    assert app.view.unread_letters == 1

    app.handle_event(_key_event(pygame.K_l))
    app.render(_surface())

    app.handle_event(_click_event((100, 160)))
    assert app.view.unread_letters == 0
    assert app.view.letters[0].status == registry.text("ui.desk.status.read")
    app.render(_surface())

    app.handle_event(_key_event(pygame.K_ESCAPE))
    app.handle_event(_key_event(pygame.K_SPACE))
    assert app.view.phase_name == registry.text("phase.economy.name")


def test_desk_renders_without_letters_and_answers_a_message(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)
    app.new_campaign()
    app.open_desk()
    app.render(_surface())

    message_id = _deliver_report(session, registry)
    app.read_message(message_id)
    assert app.view.letters[0].id == message_id
    assert not app.view.letters[0].unread

    app.answer_message(message_id, "thanks")
    assert app.view.letters[0].status == registry.text("ui.desk.status.answered")
    assert session.state.obligations.entries[0].id == "ob_000001"
    app.render(_surface())


def test_desk_reports_a_rejected_command_without_crashing(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)
    app.new_campaign()
    app.open_desk()

    app.answer_message("msg_000099", "thanks")
    app.perform_action("no_such_action")
    app.write_letter("no_such_topic")
    app.render(_surface())

    assert not app.view.campaign_finished


def test_start_screen_new_campaign_opens_the_dynasty_selector(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)
    before = app.view.campaign_id

    app.handle_event(_click_event((960, 552)))
    app.render(_surface())

    assert app.view.campaign_id == before

    app.handle_event(_click_event((1560, 928)))

    assert app.view.campaign_id != before
    assert app.view.player_name == registry.text("character.test_char_manius.name")
    app.render(_surface())


def test_dynasty_selector_can_start_another_gens(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)
    app.open_dynasty_select()
    app.render(_surface())

    app.handle_event(_click_event((370, 402)))
    app.render(_surface())
    app.handle_event(_click_event((1560, 928)))

    assert app.view.player_name == registry.text("character.test_char_aulus.name")
    assert app.view.gens_name == registry.text("gens.test_gens_cornelia.name")
    assert app.view.player_age == 45


def test_family_screen_shows_the_will_and_archive(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)
    app.new_campaign()
    app.write_will("test_char_gaius")
    message_id = _deliver_report(session, registry)
    app.read_message(message_id)
    app.archive_message(message_id)

    app.open_family()
    app.render(_surface())

    assert app.view.will is not None
    assert app.view.will.heir_id == "test_char_gaius"
    assert any(
        entry.kind_name == registry.text("archive.letter.title") for entry in app.view.archive
    )

    app.handle_event(_key_event(pygame.K_ESCAPE))
    app.handle_event(_key_event(pygame.K_SPACE))
    assert app.view.phase_name == registry.text("phase.economy.name")


def test_desk_archive_button_moves_the_selected_letter_to_the_archive(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        registry,
        campaign_seed=3,
        saves=_repository(tmp_path, registry),
    )
    app = _app(session, registry)
    app.new_campaign()
    app.write_letter("test_ask_harvest")
    app.end_turn()
    assert app.view.unread_letters == 1
    message_id = app.view.letters[0].id
    app.open_desk()
    app.render(_surface())

    app.handle_event(_click_event((100, 160)))
    app.render(_surface())
    app.handle_event(_click_event((1616, 1036)))

    letter = next(letter for letter in app.view.letters if letter.id == message_id)
    assert letter.archived
    assert not letter.can_archive
    assert any(
        entry.kind_name == registry.text("archive.letter.title") for entry in app.view.archive
    )
    app.render(_surface())
