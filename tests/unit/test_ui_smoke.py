from __future__ import annotations

from pathlib import Path

import pygame

from senator_of_rome.application.game_session import GameSession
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
    surface = _surface()
    app.render(surface)
    assert surface.get_at((SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2))[:3] != (22, 35, 47)
