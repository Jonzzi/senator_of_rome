"""MVP acceptance: the first playable cycle, deeds screen, saves and delays.

These tests drive the Pygame shell the way a player does: keyboard shortcuts,
clicks, letters, obligations, turns and quicksaves. They are intentionally
end-to-end and use the canonical Wave 0 content.
"""

from __future__ import annotations

from pathlib import Path

import pygame

from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.ports.saves import SaveSlot, SaveSlotKind
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.domain.information.messages import MessageStatus
from senator_of_rome.domain.obligations.state import ObligationStatus
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository
from senator_of_rome.presentation.pygame_ui.app import PygameApp
from senator_of_rome.presentation.pygame_ui.fonts import load_fonts
from senator_of_rome.presentation.pygame_ui.screens.desk import DeskScreen
from senator_of_rome.presentation.pygame_ui.screens.map import MapScreen
from senator_of_rome.presentation.pygame_ui.screens.obligations import ObligationsScreen
from senator_of_rome.presentation.pygame_ui.theme import SCREEN_HEIGHT, SCREEN_WIDTH

NOW_MS = 1000
QUICKSAVE = SaveSlot(SaveSlotKind.QUICKSAVE)


def _repository(tmp_path: Path, registry: ContentRegistry) -> JsonSaveRepository:
    return JsonSaveRepository(
        tmp_path,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
    )


def _app(session: GameSession, registry: ContentRegistry) -> PygameApp:
    return PygameApp(
        session=session,
        text=registry,
        generate_seed=lambda: 29,
        next_seed=3,
        fonts=load_fonts(),
        clock=lambda: NOW_MS,
    )


def _surface() -> pygame.Surface:
    return pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))


def _key_event(key: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, key=key)


def _click_event(position: tuple[int, int]) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position)


def _read_all_starting_letters(app: PygameApp) -> tuple[str, ...]:
    app.open_desk()
    message_ids = tuple(letter.id for letter in app.view.letters)
    assert len(message_ids) == 5
    for message_id in message_ids:
        app.read_message(message_id)
    assert app.view.unread_letters == 0
    return message_ids


def _summons_reply(app: PygameApp, session: GameSession) -> tuple[str, str]:
    """Return the summons message id and its first enabled reply."""
    actor = session.state.dynasty.active_character_id
    summons = next(
        message
        for message in session.state.information.messages_for(actor)
        if message.kind == "senate_summons"
    )
    letter = next(letter for letter in app.view.letters if letter.id == summons.id)
    option = next(option for option in letter.replies if option.id == "attend")
    assert option.enabled
    return summons.id, option.id


def _answer_summons(app: PygameApp, session: GameSession) -> str:
    message_id, option_id = _summons_reply(app, session)
    app.answer_message(message_id, option_id)
    obligation = app.view.obligations[0]
    assert obligation.is_open
    assert obligation.can_complete
    return obligation.id


def _prepare_deeds_and_chronicle(
    app: PygameApp,
    session: GameSession,
    registry: ContentRegistry,
) -> str:
    _read_all_starting_letters(app)
    obligation_id = _answer_summons(app, session)
    app.open_obligations()
    app.handle_event(_click_event((800, 170)))
    assert app.view.obligations[0].status_name == registry.text("obligation.status.done")
    app.close_obligations()
    for _ in range(4):
        app.advance_phase()
    app.perform_action("consult_rumors")
    assert app.view.phase_name == registry.text("phase.personal.name")
    return obligation_id


def test_mvp_acceptance_first_cycle_reaches_delayed_letters(
    tmp_path: Path,
    canonical_registry: ContentRegistry,
) -> None:
    session = GameSession.new(
        canonical_registry,
        campaign_seed=3,
        saves=_repository(tmp_path, canonical_registry),
    )
    app = _app(session, canonical_registry)

    app.new_campaign()

    assert isinstance(app.screen, DeskScreen)
    assert app.view.unread_letters == 5
    assert app.view.turn_index == 0
    app.render(_surface())

    # The map and the desk both open the deeds screen with O.
    app.close_desk()
    assert isinstance(app.screen, MapScreen)
    app.handle_event(_key_event(pygame.K_o))
    assert isinstance(app.screen, ObligationsScreen)
    assert app.view.obligations == ()
    app.render(_surface())
    app.handle_event(_key_event(pygame.K_ESCAPE))
    assert isinstance(app.screen, MapScreen)

    app.open_desk()
    app.handle_event(_key_event(pygame.K_o))
    assert isinstance(app.screen, ObligationsScreen)
    app.handle_event(_key_event(pygame.K_ESCAPE))
    assert isinstance(app.screen, MapScreen)

    _read_all_starting_letters(app)
    obligation_id = _answer_summons(app, session)
    assert obligation_id == "ob_000001"
    assert app.view.turn_index == 0

    app.handle_event(_key_event(pygame.K_o))
    assert isinstance(app.screen, ObligationsScreen)
    app.render(_surface())
    app.handle_event(_click_event((800, 170)))

    obligation = app.view.obligations[0]
    assert obligation.id == obligation_id
    assert not obligation.is_open
    assert not obligation.can_complete
    assert obligation.status_name == canonical_registry.text("obligation.status.done")
    assert app.view.ap_remaining == 2
    assert app._toast is not None
    assert app._toast.message == canonical_registry.text("ui.toast.obligation_completed")
    assert app.view.chronicle[0].text == canonical_registry.text(
        "chronicle.obligation_fulfilled"
    ).format(obligation=canonical_registry.text("obligation.kind.attend_senate"))
    app.render(_surface())

    # Personal-phase action: one localized result and one chronicle record.
    app.handle_event(_key_event(pygame.K_ESCAPE))
    app.open_desk()
    for _ in range(4):
        app.handle_event(_key_event(pygame.K_SPACE))
    assert app.view.phase_name == canonical_registry.text("phase.personal.name")

    app.perform_action("consult_rumors")

    assert app._toast is not None
    assert app._toast.message == canonical_registry.text("ui.action.consult_rumors.result")
    assert app.view.ap_remaining == 1
    assert app.view.chronicle[0].text == canonical_registry.text(
        "chronicle.action.consult_rumors"
    ).format(character=app.view.player_name)
    app.render(_surface())

    # Delayed letters arrive exactly on turns 2, 3 and 4.
    actor = session.state.dynasty.active_character_id
    expected_after_turn = {
        1: (),
        2: ("province_money_request",),
        3: ("province_money_request", "political_threat"),
        4: ("province_money_request", "political_threat", "slave_revolt"),
    }
    for turn in range(1, 5):
        app.end_turn()

        assert app.view.turn_index == turn
        queued = tuple(
            message.kind
            for message in session.state.information.messages_for(actor)
            if message.status is MessageStatus.QUEUED
        )
        assert queued == expected_after_turn[turn]
        assert app.view.unread_letters == len(queued)
        app.render(_surface())

    assert session.state.obligations.entries[0].status is ObligationStatus.DONE
    assert len(app.view.chronicle) == 2

    app.open_desk()
    for letter in app.view.letters:
        if letter.unread:
            app.read_message(letter.id)
    assert app.view.unread_letters == 0
    app.render(_surface())


def test_mvp_acceptance_quicksave_roundtrips_deeds_stats_and_chronicle(
    tmp_path: Path,
    canonical_registry: ContentRegistry,
) -> None:
    repository = _repository(tmp_path, canonical_registry)
    session = GameSession.new(
        canonical_registry,
        campaign_seed=3,
        saves=repository,
    )
    app = _app(session, canonical_registry)
    app.new_campaign()
    obligation_id = _prepare_deeds_and_chronicle(app, session, canonical_registry)

    assert app.view.obligations[0].id == obligation_id
    assert app.view.obligations[0].status_name == canonical_registry.text("obligation.status.done")
    assert app.view.chronicle
    assert isinstance(app.screen, MapScreen)

    # F5 writes the quicksave through the keyboard shortcut.
    app.handle_event(_key_event(pygame.K_F5))

    assert repository.paths.path_for(QUICKSAVE).is_file()
    assert app._toast is not None
    assert app._toast.message == canonical_registry.text("ui.save.saved")

    saved_state = repository.load(QUICKSAVE).state
    saved_hash = session.state_hash()
    saved_turn = app.view.turn_index
    saved_player_id = app.view.player_id
    saved_obligations = app.view.obligations
    saved_chronicle = app.view.chronicle
    saved_family = app.view.family
    saved_reputation = app.view.gens_reputation
    saved_social_class = app.view.social_class_name
    assert saved_state == session.state

    # Mutate the campaign: an extra turn and a new delayed letter.
    app.end_turn()
    app.end_turn()
    assert app.view.turn_index == saved_turn + 2
    assert session.state_hash() != saved_hash
    assert app.view.unread_letters == 1

    # F9 restores the same state, view data and hash.
    app.handle_event(_key_event(pygame.K_F9))

    assert session.state_hash() == saved_hash
    assert session.state == saved_state
    assert app.view.turn_index == saved_turn
    assert app.view.player_id == saved_player_id
    assert app.view.obligations == saved_obligations
    assert app.view.chronicle == saved_chronicle
    assert app.view.family == saved_family
    assert app.view.gens_reputation == saved_reputation
    assert app.view.social_class_name == saved_social_class
    assert app._toast is not None
    assert app._toast.message == canonical_registry.text("ui.save.loaded")
    app.render(_surface())
