"""New campaign setup: choose a gens and a starting character."""

from __future__ import annotations

import pygame

from senator_of_rome.application.views.dynasty_view import (
    CharacterChoiceView,
    DynastyChoiceView,
)
from senator_of_rome.presentation.pygame_ui.map_renderer import MapRenderer
from senator_of_rome.presentation.pygame_ui.screens.base import Screen, UiController
from senator_of_rome.presentation.pygame_ui.text import draw_text_centered, wrap_text
from senator_of_rome.presentation.pygame_ui.theme import (
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from senator_of_rome.presentation.pygame_ui.widgets import Button, draw_panel

_PANEL_WIDTH = 1680
_PANEL_HEIGHT = 880
_PANEL_X = (SCREEN_WIDTH - _PANEL_WIDTH) // 2
_PANEL_Y = (SCREEN_HEIGHT - _PANEL_HEIGHT) // 2
_LIST_TOP = _PANEL_Y + 150
_LIST_HEIGHT = _PANEL_HEIGHT - 240
_DYNASTY_X = _PANEL_X + 40
_DYNASTY_WIDTH = 420
_CHARACTER_X = _DYNASTY_X + _DYNASTY_WIDTH + 40
_CHARACTER_WIDTH = 700
_DETAIL_X = _CHARACTER_X + _CHARACTER_WIDTH + 40
_DETAIL_WIDTH = _PANEL_X + _PANEL_WIDTH - 40 - _DETAIL_X
_ROW_HEIGHT = 56
_ROW_GAP = 8
_BUTTON_WIDTH = 240
_BUTTON_HEIGHT = 48
_BUTTON_Y = _PANEL_Y + _PANEL_HEIGHT - 76


def _row_rect(x: int, width: int, index: int) -> pygame.Rect:
    return pygame.Rect(
        x + 12,
        _LIST_TOP + 60 + index * (_ROW_HEIGHT + _ROW_GAP),
        width - 24,
        _ROW_HEIGHT,
    )


def _visible_rows() -> int:
    return max(1, (_LIST_HEIGHT - 60 + _ROW_GAP) // (_ROW_HEIGHT + _ROW_GAP))


class DynastySelectScreen(Screen):
    """Pick one authored dynasty and one of its living members."""

    def __init__(self) -> None:
        self._renderer = MapRenderer()
        self._background: pygame.Surface | None = None
        self._mouse_pos: tuple[int, int] = (0, 0)
        self._options: tuple[DynastyChoiceView, ...] = ()
        self._dynasty_index = 0
        self._dynasty_offset = 0
        self._character_id: str | None = None
        self._character_offset = 0
        self._back_button = Button(
            pygame.Rect(_DYNASTY_X, _BUTTON_Y, _BUTTON_WIDTH, _BUTTON_HEIGHT),
            "",
            "back",
        )
        self._start_button = Button(
            pygame.Rect(_DETAIL_X, _BUTTON_Y, _DETAIL_WIDTH, _BUTTON_HEIGHT),
            "",
            "start",
        )

    def on_enter(self, controller: UiController) -> None:
        self._background = None
        self._options = controller.dynasty_options()
        self._dynasty_index = 0
        self._dynasty_offset = 0
        self._character_offset = 0
        self._select_default_character()

    # -- selection --------------------------------------------------------

    def _dynasty(self) -> DynastyChoiceView | None:
        if not self._options:
            return None
        return self._options[self._dynasty_index]

    def _selected_character(self) -> CharacterChoiceView | None:
        dynasty = self._dynasty()
        if dynasty is None or self._character_id is None:
            return None
        return next(
            (character for character in dynasty.characters if character.id == self._character_id),
            None,
        )

    def _select_default_character(self) -> None:
        dynasty = self._dynasty()
        self._character_id = None if dynasty is None else dynasty.default_character_id
        self._character_offset = 0

    def _select_dynasty(self, index: int) -> None:
        if not 0 <= index < len(self._options):
            return
        if index == self._dynasty_index:
            return
        self._dynasty_index = index
        self._select_default_character()

    # -- events -----------------------------------------------------------

    def handle_event(
        self,
        event: pygame.event.Event,
        controller: UiController,
    ) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                controller.open_start_menu()
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._start(controller)
            return
        if event.type == pygame.MOUSEMOTION:
            self._mouse_pos = event.pos
            return
        if event.type == pygame.MOUSEWHEEL:
            self._scroll(event, event.y)
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._mouse_pos = event.pos
            self._handle_click(event.pos, controller)

    def _scroll(self, event: pygame.event.Event, direction: int) -> None:
        dynasty = self._dynasty()
        characters = 0 if dynasty is None else len(dynasty.characters)
        if pygame.Rect(
            _CHARACTER_X,
            _LIST_TOP,
            _CHARACTER_WIDTH,
            _LIST_HEIGHT,
        ).collidepoint(event.pos):
            maximum = max(0, characters - _visible_rows())
            self._character_offset = max(0, min(maximum, self._character_offset - direction))
        elif pygame.Rect(
            _DYNASTY_X,
            _LIST_TOP,
            _DYNASTY_WIDTH,
            _LIST_HEIGHT,
        ).collidepoint(event.pos):
            maximum = max(0, len(self._options) - _visible_rows())
            self._dynasty_offset = max(0, min(maximum, self._dynasty_offset - direction))

    def _handle_click(self, position: tuple[int, int], controller: UiController) -> None:
        if self._back_button.hit(position):
            controller.open_start_menu()
            return
        if self._start_button.hit(position):
            self._start(controller)
            return

        for index in range(len(self._options)):
            row = _row_rect(_DYNASTY_X, _DYNASTY_WIDTH, index - self._dynasty_offset)
            if not pygame.Rect(
                _DYNASTY_X,
                _LIST_TOP,
                _DYNASTY_WIDTH,
                _LIST_HEIGHT,
            ).contains(row):
                continue
            if row.collidepoint(position):
                self._select_dynasty(index)
                return

        dynasty = self._dynasty()
        if dynasty is None:
            return
        for index, character in enumerate(dynasty.characters):
            row = _row_rect(
                _CHARACTER_X,
                _CHARACTER_WIDTH,
                index - self._character_offset,
            )
            if not pygame.Rect(
                _CHARACTER_X,
                _LIST_TOP,
                _CHARACTER_WIDTH,
                _LIST_HEIGHT,
            ).contains(row):
                continue
            if row.collidepoint(position):
                self._character_id = character.id
                return

    def _start(self, controller: UiController) -> None:
        dynasty = self._dynasty()
        character = self._selected_character()
        if dynasty is None or character is None:
            return
        controller.new_campaign(dynasty.id, character.id)

    # -- drawing ----------------------------------------------------------

    def draw(
        self,
        surface: pygame.Surface,
        controller: UiController,
        now_ms: int,
    ) -> None:
        surface.blit(self._background_surface(controller), (0, 0))
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((4, 8, 12, 190))
        surface.blit(overlay, (0, 0))

        fonts = controller.fonts
        theme = controller.theme
        panel = pygame.Rect(_PANEL_X, _PANEL_Y, _PANEL_WIDTH, _PANEL_HEIGHT)
        draw_panel(surface, panel, theme.panel, border=theme.accent, radius=10)
        draw_text_centered(
            surface,
            [controller.text("ui.dynasty_select.title")],
            fonts.heading,
            theme.text,
            (panel.centerx, panel.y + 46),
        )
        draw_text_centered(
            surface,
            [controller.text("ui.dynasty_select.subtitle")],
            fonts.small,
            theme.text_muted,
            (panel.centerx, panel.y + 92),
        )

        self._draw_dynasties(surface, controller)
        self._draw_characters(surface, controller)
        self._draw_details(surface, controller)

        dynasty = self._dynasty()
        character = self._selected_character()
        self._back_button.label = controller.text("ui.dynasty_select.back")
        self._start_button.label = controller.text("ui.dynasty_select.start")
        self._start_button.enabled = dynasty is not None and character is not None
        self._back_button.draw(surface, fonts, theme, self._mouse_pos)
        self._start_button.draw(surface, fonts, theme, self._mouse_pos)

        if dynasty is None or not dynasty.characters:
            draw_text_centered(
                surface,
                [controller.text("ui.dynasty_select.no_selection")],
                fonts.body,
                theme.text_muted,
                (panel.centerx, panel.centery),
            )

    def _draw_dynasties(self, surface: pygame.Surface, controller: UiController) -> None:
        fonts = controller.fonts
        theme = controller.theme
        panel = pygame.Rect(_DYNASTY_X, _LIST_TOP, _DYNASTY_WIDTH, _LIST_HEIGHT)
        draw_panel(surface, panel, theme.panel_soft, border=theme.accent, radius=8)
        heading = fonts.heading.render(
            controller.text("ui.dynasty_select.dynasties"),
            True,
            theme.text,
        )
        surface.blit(heading, (panel.x + 20, panel.y + 16))

        for index in range(self._dynasty_offset, len(self._options)):
            row = _row_rect(
                _DYNASTY_X,
                _DYNASTY_WIDTH,
                index - self._dynasty_offset,
            )
            if not panel.contains(row):
                break
            dynasty = self._options[index]
            button = Button(row, dynasty.name, dynasty.id)
            button.draw(
                surface,
                fonts,
                theme,
                self._mouse_pos,
                selected=index == self._dynasty_index,
            )

    def _draw_characters(self, surface: pygame.Surface, controller: UiController) -> None:
        fonts = controller.fonts
        theme = controller.theme
        panel = pygame.Rect(_CHARACTER_X, _LIST_TOP, _CHARACTER_WIDTH, _LIST_HEIGHT)
        draw_panel(surface, panel, theme.panel_soft, border=theme.accent, radius=8)
        heading = fonts.heading.render(
            controller.text("ui.dynasty_select.characters"),
            True,
            theme.text,
        )
        surface.blit(heading, (panel.x + 20, panel.y + 16))

        dynasty = self._dynasty()
        if dynasty is None:
            return
        for index, character in enumerate(dynasty.characters):
            row = _row_rect(
                _CHARACTER_X,
                _CHARACTER_WIDTH,
                index - self._character_offset,
            )
            if not panel.contains(row):
                continue
            label = " · ".join(
                part for part in (character.name, character.age_label, character.stage_name) if part
            )
            button = Button(row, label, character.id)
            button.draw(
                surface,
                fonts,
                theme,
                self._mouse_pos,
                selected=character.id == self._character_id,
            )

    def _draw_details(self, surface: pygame.Surface, controller: UiController) -> None:
        fonts = controller.fonts
        theme = controller.theme
        panel = pygame.Rect(_DETAIL_X, _LIST_TOP, _DETAIL_WIDTH, _LIST_HEIGHT)
        draw_panel(surface, panel, theme.panel_soft, border=theme.accent, radius=8)
        heading = fonts.heading.render(
            controller.text("ui.dynasty_select.characters"),
            True,
            theme.text,
        )
        surface.blit(heading, (panel.x + 16, panel.y + 16))

        character = self._selected_character()
        dynasty = self._dynasty()
        if character is None or dynasty is None:
            return
        x = panel.x + 16
        y = panel.y + 72
        for line in wrap_text(character.name, fonts.body, panel.width - 32):
            surface.blit(fonts.body.render(line, True, theme.text), (x, y))
            y += fonts.body.get_height() + 4
        y += 12
        lines = (
            character.age_label,
            controller.text("ui.dynasty_select.stage").format(stage=character.stage_name),
            controller.text("ui.family.sex").format(sex=character.sex),
        )
        for line in lines:
            surface.blit(fonts.small.render(line, True, theme.text_muted), (x, y))
            y += fonts.small.get_height() + 8
        if character.is_default:
            y += 8
            surface.blit(
                fonts.small.render(
                    controller.text("ui.dynasty_select.default"),
                    True,
                    theme.highlight,
                ),
                (x, y),
            )
            y += fonts.small.get_height() + 8
        y += 16
        law_lines = wrap_text(
            controller.text("ui.dynasty_select.law").format(law=dynasty.law_name),
            fonts.small,
            panel.width - 32,
        )
        for line in law_lines:
            surface.blit(fonts.small.render(line, True, theme.text_muted), (x, y))
            y += fonts.small.get_height() + 6

    def _background_surface(self, controller: UiController) -> pygame.Surface:
        if self._background is not None:
            return self._background
        background = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        background.fill(controller.theme.background)
        view = controller.view.map
        if (view.width, view.height) == (SCREEN_WIDTH, SCREEN_HEIGHT):
            fonts = controller.fonts
            self._renderer.render(
                background,
                view,
                title_font=fonts.heading,
                label_font=fonts.small,
                small_font=fonts.tiny,
                show_title=False,
                show_legend=False,
            )
        self._background = background
        return background
