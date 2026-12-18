"""Family, will and the gens archive."""

from __future__ import annotations

import pygame

from senator_of_rome.application.views.player_view import (
    ArchiveEntryView,
    FamilyMemberView,
)
from senator_of_rome.presentation.pygame_ui.hints import draw_hint
from senator_of_rome.presentation.pygame_ui.screens.base import Screen, UiController
from senator_of_rome.presentation.pygame_ui.text import (
    draw_text_block,
    draw_text_centered,
    wrap_text,
)
from senator_of_rome.presentation.pygame_ui.theme import (
    BUTTON_HEIGHT,
    MARGIN,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TOP_BAR_HEIGHT,
)
from senator_of_rome.presentation.pygame_ui.top_bar import draw_top_bar
from senator_of_rome.presentation.pygame_ui.widgets import Button, draw_panel

_CONTENT_TOP = TOP_BAR_HEIGHT + MARGIN
_CONTENT_HEIGHT = SCREEN_HEIGHT - _CONTENT_TOP - MARGIN - BUTTON_HEIGHT - MARGIN
_PANEL_GAP = 20
_FAMILY_WIDTH = 560
_WILL_WIDTH = 460
_ARCHIVE_WIDTH = SCREEN_WIDTH - MARGIN * 2 - _FAMILY_WIDTH - _WILL_WIDTH - _PANEL_GAP * 2
_FAMILY_RECT = pygame.Rect(MARGIN, _CONTENT_TOP, _FAMILY_WIDTH, _CONTENT_HEIGHT)
_WILL_RECT = pygame.Rect(
    _FAMILY_RECT.right + _PANEL_GAP,
    _CONTENT_TOP,
    _WILL_WIDTH,
    _CONTENT_HEIGHT,
)
_ARCHIVE_RECT = pygame.Rect(
    _WILL_RECT.right + _PANEL_GAP,
    _CONTENT_TOP,
    _ARCHIVE_WIDTH,
    _CONTENT_HEIGHT,
)
_FAMILY_LIST_HEIGHT = 400
_ARCHIVE_LIST_HEIGHT = 340
_ROW_HEIGHT = 56
_ROW_GAP = 8
_HEIR_HEIGHT = 48
_HEIR_GAP = 8
_TEXT_LEFT = 20
_CLOSE_WIDTH = 180
_OBLIGATIONS_WIDTH = 160


def _row_rect(x: int, y: int, width: int, index: int) -> pygame.Rect:
    return pygame.Rect(
        x + 12,
        y + index * (_ROW_HEIGHT + _ROW_GAP),
        width - 24,
        _ROW_HEIGHT,
    )


def _visible_rows(area_height: int, row_height: int, gap: int) -> int:
    return max(1, (area_height - 60 + gap) // (row_height + gap))


def archive_row_label(kind_name: str, title: str) -> str:
    """Return a row label without repeating the kind when it equals the title."""
    if kind_name == title:
        return title
    return f"{kind_name} · {title}"


def archive_meta_label(kind_name: str, title: str, date_label: str) -> str:
    """Return the archive detail meta line, omitting a duplicate kind."""
    if kind_name == title:
        return date_label
    return f"{kind_name} · {date_label}"


class FamilyScreen(Screen):
    """Show relatives, the current will, heir choices and the archive."""

    def __init__(self) -> None:
        self._mouse_pos: tuple[int, int] = (0, 0)
        self._selected_member_id: str | None = None
        self._selected_archive_id: str | None = None
        self._family_offset = 0
        self._heir_offset = 0
        self._archive_offset = 0
        self._close_button = Button(
            pygame.Rect(
                SCREEN_WIDTH - MARGIN - _CLOSE_WIDTH,
                SCREEN_HEIGHT - MARGIN - BUTTON_HEIGHT,
                _CLOSE_WIDTH,
                BUTTON_HEIGHT,
            ),
            "",
            "close",
        )
        self._obligations_button = Button(
            pygame.Rect(
                SCREEN_WIDTH - MARGIN - _CLOSE_WIDTH - _PANEL_GAP - _OBLIGATIONS_WIDTH,
                SCREEN_HEIGHT - MARGIN - BUTTON_HEIGHT,
                _OBLIGATIONS_WIDTH,
                BUTTON_HEIGHT,
            ),
            "",
            "obligations",
        )

    def on_enter(self, controller: UiController) -> None:
        view = controller.view
        active = next((member for member in view.family if member.is_active), None)
        self._selected_member_id = None if active is None else active.id
        self._selected_archive_id = view.archive[-1].id if view.archive else None
        self._family_offset = 0
        self._heir_offset = 0
        self._archive_offset = 0

    # -- events -----------------------------------------------------------

    def handle_event(
        self,
        event: pygame.event.Event,
        controller: UiController,
    ) -> None:
        if event.type == pygame.KEYDOWN:
            self._handle_key(event.key, controller)
            return
        if event.type == pygame.MOUSEMOTION:
            self._mouse_pos = event.pos
            return
        if event.type == pygame.MOUSEWHEEL:
            self._scroll(event, event.y, controller)
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._mouse_pos = event.pos
            self._handle_click(event.pos, controller)

    def _handle_key(self, key: int, controller: UiController) -> None:
        if key in (pygame.K_ESCAPE, pygame.K_f):
            controller.close_family()
        elif key == pygame.K_o:
            controller.open_obligations()
        elif key == pygame.K_F5:
            controller.quicksave()
        elif key == pygame.K_F9:
            controller.quickload()

    def _scroll(
        self,
        event: pygame.event.Event,
        direction: int,
        controller: UiController,
    ) -> None:
        view = controller.view
        family_list = pygame.Rect(
            _FAMILY_RECT.x,
            _FAMILY_RECT.y + 60,
            _FAMILY_RECT.width,
            _FAMILY_LIST_HEIGHT - 60,
        )
        if family_list.collidepoint(event.pos):
            visible = _visible_rows(_FAMILY_LIST_HEIGHT, _ROW_HEIGHT, _ROW_GAP)
            maximum = max(0, len(view.family) - visible)
            self._family_offset = max(0, min(maximum, self._family_offset - direction))
            return
        if _WILL_RECT.collidepoint(event.pos):
            top = self._heir_buttons_top(controller)
            visible = max(1, (_WILL_RECT.bottom - 24 - top) // (_HEIR_HEIGHT + _HEIR_GAP))
            maximum = max(0, len(view.heir_options) - visible)
            self._heir_offset = max(0, min(maximum, self._heir_offset - direction))
            return
        archive_list = pygame.Rect(
            _ARCHIVE_RECT.x,
            _ARCHIVE_RECT.y + 60,
            _ARCHIVE_RECT.width,
            _ARCHIVE_LIST_HEIGHT - 60,
        )
        if archive_list.collidepoint(event.pos):
            visible = _visible_rows(_ARCHIVE_LIST_HEIGHT, _ROW_HEIGHT, _ROW_GAP)
            maximum = max(0, len(view.archive) - visible)
            self._archive_offset = max(0, min(maximum, self._archive_offset - direction))

    # -- drawing ----------------------------------------------------------

    def draw(
        self,
        surface: pygame.Surface,
        controller: UiController,
        now_ms: int,
    ) -> None:
        theme = controller.theme
        surface.fill(theme.background)
        draw_top_bar(surface, controller)
        self._normalise_selection(controller)
        for rect in (_FAMILY_RECT, _WILL_RECT, _ARCHIVE_RECT):
            draw_panel(surface, rect, theme.panel_soft, border=theme.accent, radius=8)
        self._draw_family(surface, controller)
        self._draw_will(surface, controller)
        self._draw_archive(surface, controller)
        self._close_button.label = controller.text("ui.family.close")
        self._close_button.draw(surface, controller.fonts, theme, self._mouse_pos)
        self._obligations_button.label = controller.text("ui.map.obligations_empty")
        self._obligations_button.draw(
            surface,
            controller.fonts,
            theme,
            self._mouse_pos,
        )
        draw_hint(
            surface,
            controller,
            "ui.hint.family",
            top=SCREEN_HEIGHT - MARGIN - BUTTON_HEIGHT + 6,
        )

    def _normalise_selection(self, controller: UiController) -> None:
        view = controller.view
        if self._selected_member_id not in {member.id for member in view.family}:
            active = next((member for member in view.family if member.is_active), None)
            self._selected_member_id = None if active is None else active.id
        if self._selected_archive_id not in {entry.id for entry in view.archive}:
            self._selected_archive_id = view.archive[-1].id if view.archive else None

    def _selected_member(self, controller: UiController) -> FamilyMemberView | None:
        return next(
            (member for member in controller.view.family if member.id == self._selected_member_id),
            None,
        )

    def _selected_archive(self, controller: UiController) -> ArchiveEntryView | None:
        return next(
            (entry for entry in controller.view.archive if entry.id == self._selected_archive_id),
            None,
        )

    def _member_label(self, controller: UiController, member: FamilyMemberView) -> str:
        parts = [member.name, member.age_label]
        if not member.alive:
            parts.append(controller.text("ui.family.dead"))
        elif member.is_active:
            parts.append(controller.text("ui.family.active"))
        return " · ".join(part for part in parts if part)

    def _draw_family(self, surface: pygame.Surface, controller: UiController) -> None:
        fonts = controller.fonts
        theme = controller.theme
        heading = fonts.heading.render(controller.text("ui.family.members"), True, theme.text)
        surface.blit(heading, (_FAMILY_RECT.x + _TEXT_LEFT, _FAMILY_RECT.y + 18))

        members = controller.view.family
        list_top = _FAMILY_RECT.y + 60
        visible = _visible_rows(_FAMILY_LIST_HEIGHT, _ROW_HEIGHT, _ROW_GAP)
        for index in range(self._family_offset, min(len(members), self._family_offset + visible)):
            member = members[index]
            row = _row_rect(
                _FAMILY_RECT.x,
                list_top,
                _FAMILY_RECT.width,
                index - self._family_offset,
            )
            button = Button(row, self._member_label(controller, member), member.id)
            button.draw(
                surface,
                fonts,
                theme,
                self._mouse_pos,
                selected=member.id == self._selected_member_id,
            )

        detail = pygame.Rect(
            _FAMILY_RECT.x + 12,
            _FAMILY_RECT.y + _FAMILY_LIST_HEIGHT,
            _FAMILY_RECT.width - 24,
            _FAMILY_RECT.height - _FAMILY_LIST_HEIGHT - 12,
        )
        draw_panel(surface, detail, theme.panel, border=theme.accent, radius=6)
        selected_member = self._selected_member(controller)
        if selected_member is None:
            return
        padding = 16
        left_width = (detail.width - padding * 3) * 52 // 100
        left_x = detail.x + padding
        right_x = left_x + left_width + padding
        right_width = detail.right - padding - right_x

        y = detail.y + 14
        for line in wrap_text(selected_member.name, fonts.heading, left_width):
            surface.blit(fonts.heading.render(line, True, theme.text), (left_x, y))
            y += fonts.heading.get_height() + 2
        y += 8

        lines: list[tuple[str, str]] = [
            (
                controller.text("ui.family.sex").format(sex=selected_member.sex),
                theme.text_muted,
            )
        ]
        if selected_member.status_name:
            lines.append(
                (
                    controller.text("ui.family.status").format(status=selected_member.status_name),
                    theme.text_muted,
                )
            )
        if selected_member.is_head_of_gens:
            lines.append((controller.text("ui.family.head_of_gens"), theme.accent))
        lines.append((selected_member.age_label, theme.text_muted))
        if not selected_member.alive:
            lines.append((controller.text("ui.family.dead"), theme.danger))
        elif selected_member.is_active:
            lines.append((controller.text("ui.family.active"), theme.accent))
        if selected_member.death_age_label is not None:
            lines.append((selected_member.death_age_label, theme.text_muted))
        lines.append(
            (
                controller.text("ui.family.office").format(office=selected_member.office_name)
                if selected_member.office_name is not None
                else controller.text("ui.family.no_office"),
                theme.text_muted,
            )
        )
        if selected_member.former_offices:
            lines.append(
                (
                    controller.text("ui.family.former_offices").format(
                        offices=", ".join(selected_member.former_offices)
                    ),
                    theme.text_muted,
                )
            )
        lines.append(
            (
                controller.text("ui.family.epithets").format(
                    epithets=", ".join(selected_member.epithets)
                )
                if selected_member.epithets
                else controller.text("ui.family.no_epithets"),
                theme.text_muted,
            )
        )
        lines.append(
            (
                controller.text("ui.family.traits").format(traits=", ".join(selected_member.traits))
                if selected_member.traits
                else controller.text("ui.family.no_traits"),
                theme.text_muted,
            )
        )
        if selected_member.father_name is not None:
            lines.append(
                (
                    controller.text("ui.family.father").format(name=selected_member.father_name),
                    theme.text_muted,
                )
            )
        if selected_member.mother_name is not None:
            lines.append(
                (
                    controller.text("ui.family.mother").format(name=selected_member.mother_name),
                    theme.text_muted,
                )
            )
        if selected_member.spouse_name is not None:
            lines.append(
                (
                    controller.text("ui.family.spouse").format(spouse=selected_member.spouse_name),
                    theme.text_muted,
                )
            )
        for raw_line, color in lines:
            for line in wrap_text(raw_line, fonts.small, left_width):
                surface.blit(fonts.small.render(line, True, color), (left_x, y))
                y += fonts.small.get_height() + 3

        y = detail.y + 14
        surface.blit(
            fonts.small.render(controller.text("ui.character.stats"), True, theme.text),
            (right_x, y),
        )
        y += fonts.small.get_height() + 6
        for stat in selected_member.stats:
            line = controller.text("ui.stat.format").format(
                name=stat.name,
                value=stat.value,
            )
            surface.blit(fonts.small.render(line, True, theme.text_muted), (right_x, y))
            y += fonts.small.get_height() + 3
        y += 10
        surface.blit(
            fonts.small.render(
                controller.text("ui.reputation.title"),
                True,
                theme.text,
            ),
            (right_x, y),
        )
        y += fonts.small.get_height() + 6
        for reputation in controller.view.gens_reputation:
            line = controller.text("ui.reputation.format").format(
                group=reputation.group,
                value=reputation.value,
            )
            surface.blit(fonts.small.render(line, True, theme.text_muted), (right_x, y))
            y += fonts.small.get_height() + 3
        if controller.view.social_class_name:
            y += 10
            for line in wrap_text(
                controller.text("ui.family.social_class").format(
                    social_class=controller.view.social_class_name
                ),
                fonts.small,
                right_width,
            ):
                surface.blit(fonts.small.render(line, True, theme.text_muted), (right_x, y))
                y += fonts.small.get_height() + 3

    def _draw_will(self, surface: pygame.Surface, controller: UiController) -> None:
        fonts = controller.fonts
        theme = controller.theme
        view = controller.view
        x = _WILL_RECT.x + _TEXT_LEFT
        y = _WILL_RECT.y + 18
        heading = fonts.heading.render(controller.text("ui.family.will"), True, theme.text)
        surface.blit(heading, (x, y))
        y += heading.get_height() + 14

        if view.will is None:
            surface.blit(
                fonts.body.render(controller.text("ui.family.no_will"), True, theme.text_muted),
                (x, y),
            )
            y += fonts.body.get_height() + 10
        else:
            for line in wrap_text(
                controller.text("ui.family.will_heir").format(name=view.will.heir_name),
                fonts.body,
                _WILL_RECT.width - _TEXT_LEFT * 2,
            ):
                surface.blit(fonts.body.render(line, True, theme.text), (x, y))
                y += fonts.body.get_height() + 4
            y += 6
            for line in wrap_text(
                controller.text("ui.family.will_written").format(date=view.will.written_label),
                fonts.small,
                _WILL_RECT.width - _TEXT_LEFT * 2,
            ):
                surface.blit(fonts.small.render(line, True, theme.text_muted), (x, y))
                y += fonts.small.get_height() + 4
            y += 16

        pygame.draw.line(
            surface,
            theme.accent,
            (x, y),
            (_WILL_RECT.right - _TEXT_LEFT, y),
            1,
        )
        y += 16
        subheading = fonts.small.render(
            controller.text("ui.family.write_will"),
            True,
            theme.text,
        )
        surface.blit(subheading, (x, y))
        y += subheading.get_height() + 4
        cost = fonts.small.render(view.will_ap_label, True, theme.text_muted)
        surface.blit(cost, (x, y))
        y += cost.get_height() + 12

        if not view.heir_options:
            surface.blit(
                fonts.small.render(
                    controller.text("ui.family.no_heirs"),
                    True,
                    theme.text_muted,
                ),
                (x, y),
            )
            return
        visible = max(1, (_WILL_RECT.bottom - 24 - y) // (_HEIR_HEIGHT + _HEIR_GAP))
        heirs = view.heir_options
        for index in range(self._heir_offset, min(len(heirs), self._heir_offset + visible)):
            heir = heirs[index]
            rect = pygame.Rect(
                _WILL_RECT.x + 12,
                y + (index - self._heir_offset) * (_HEIR_HEIGHT + _HEIR_GAP),
                _WILL_RECT.width - 24,
                _HEIR_HEIGHT,
            )
            label = f"{heir.name} · {heir.age_label}"
            button = Button(rect, label, heir.id)
            button.enabled = view.can_write_will
            button.draw(
                surface,
                fonts,
                theme,
                self._mouse_pos,
                selected=view.will is not None and view.will.heir_id == heir.id,
            )

    def _draw_archive(self, surface: pygame.Surface, controller: UiController) -> None:
        fonts = controller.fonts
        theme = controller.theme
        entries = controller.view.archive
        heading = fonts.heading.render(controller.text("ui.family.archive"), True, theme.text)
        surface.blit(heading, (_ARCHIVE_RECT.x + _TEXT_LEFT, _ARCHIVE_RECT.y + 18))

        list_top = _ARCHIVE_RECT.y + 60
        visible = _visible_rows(_ARCHIVE_LIST_HEIGHT, _ROW_HEIGHT, _ROW_GAP)
        if not entries:
            draw_text_centered(
                surface,
                [controller.text("ui.family.no_archive")],
                fonts.body,
                theme.text_muted,
                (
                    _ARCHIVE_RECT.centerx,
                    _ARCHIVE_RECT.y + _ARCHIVE_LIST_HEIGHT // 2,
                ),
            )
        for index in range(
            self._archive_offset,
            min(len(entries), self._archive_offset + visible),
        ):
            entry = entries[index]
            row = _row_rect(
                _ARCHIVE_RECT.x,
                list_top,
                _ARCHIVE_RECT.width,
                index - self._archive_offset,
            )
            button = Button(row, archive_row_label(entry.kind_name, entry.title), entry.id)
            button.draw(
                surface,
                fonts,
                theme,
                self._mouse_pos,
                selected=entry.id == self._selected_archive_id,
            )

        detail = pygame.Rect(
            _ARCHIVE_RECT.x + 12,
            _ARCHIVE_RECT.y + _ARCHIVE_LIST_HEIGHT,
            _ARCHIVE_RECT.width - 24,
            _ARCHIVE_RECT.height - _ARCHIVE_LIST_HEIGHT - 12,
        )
        draw_panel(surface, detail, theme.panel, border=theme.accent, radius=6)
        selected_entry = self._selected_archive(controller)
        if selected_entry is None:
            return
        x = detail.x + 16
        y = detail.y + 14
        for line in wrap_text(selected_entry.title, fonts.heading, detail.width - 32):
            surface.blit(fonts.heading.render(line, True, theme.text), (x, y))
            y += fonts.heading.get_height() + 2
        y += 6
        meta = archive_meta_label(
            selected_entry.kind_name,
            selected_entry.title,
            selected_entry.date_label,
        )
        surface.blit(fonts.small.render(meta, True, theme.text_muted), (x, y))
        y += fonts.small.get_height() + 8
        for line in wrap_text(selected_entry.note, fonts.small, detail.width - 32):
            surface.blit(fonts.small.render(line, True, theme.text_muted), (x, y))
            y += fonts.small.get_height() + 4
        y += 12
        if selected_entry.text:
            line_height = fonts.body.get_height() + 6
            available = detail.bottom - y - 12
            max_lines = max(1, available // line_height)
            lines = wrap_text(selected_entry.text, fonts.body, detail.width - 32)
            draw_text_block(
                surface,
                lines[:max_lines],
                fonts.body,
                theme.text,
                (x, y),
                line_gap=6,
            )

    # -- input ------------------------------------------------------------

    def _handle_click(
        self,
        position: tuple[int, int],
        controller: UiController,
    ) -> None:
        if self._close_button.hit(position):
            controller.close_family()
            return
        if self._obligations_button.hit(position):
            controller.open_obligations()
            return

        view = controller.view
        visible = _visible_rows(_FAMILY_LIST_HEIGHT, _ROW_HEIGHT, _ROW_GAP)
        for index in range(
            self._family_offset, min(len(view.family), self._family_offset + visible)
        ):
            row = _row_rect(
                _FAMILY_RECT.x,
                _FAMILY_RECT.y + 60,
                _FAMILY_RECT.width,
                index - self._family_offset,
            )
            if row.collidepoint(position):
                self._selected_member_id = view.family[index].id
                return

        if view.heir_options:
            y = self._heir_buttons_top(controller)
            visible_heirs = max(1, (_WILL_RECT.bottom - 24 - y) // (_HEIR_HEIGHT + _HEIR_GAP))
            for index in range(
                self._heir_offset,
                min(len(view.heir_options), self._heir_offset + visible_heirs),
            ):
                rect = pygame.Rect(
                    _WILL_RECT.x + 12,
                    y + (index - self._heir_offset) * (_HEIR_HEIGHT + _HEIR_GAP),
                    _WILL_RECT.width - 24,
                    _HEIR_HEIGHT,
                )
                if rect.collidepoint(position):
                    if view.can_write_will:
                        controller.write_will(view.heir_options[index].id)
                    return

        visible_archive = _visible_rows(_ARCHIVE_LIST_HEIGHT, _ROW_HEIGHT, _ROW_GAP)
        for index in range(
            self._archive_offset,
            min(len(view.archive), self._archive_offset + visible_archive),
        ):
            row = _row_rect(
                _ARCHIVE_RECT.x,
                _ARCHIVE_RECT.y + 60,
                _ARCHIVE_RECT.width,
                index - self._archive_offset,
            )
            if row.collidepoint(position):
                self._selected_archive_id = view.archive[index].id
                return

    def _heir_buttons_top(self, controller: UiController) -> int:
        # Keep in sync with :meth:`_draw_will`; the will block height depends on
        # whether a will exists and how its labels wrap.
        fonts = controller.fonts
        view = controller.view
        y = _WILL_RECT.y + 18 + fonts.heading.get_height() + 14
        if view.will is None:
            y += fonts.body.get_height() + 10
        else:
            will_lines = wrap_text(
                controller.text("ui.family.will_heir").format(name=view.will.heir_name),
                fonts.body,
                _WILL_RECT.width - _TEXT_LEFT * 2,
            )
            y += sum(fonts.body.get_height() + 4 for _ in will_lines) + 6
            written_lines = wrap_text(
                controller.text("ui.family.will_written").format(date=view.will.written_label),
                fonts.small,
                _WILL_RECT.width - _TEXT_LEFT * 2,
            )
            y += sum(fonts.small.get_height() + 4 for _ in written_lines) + 16
        y += 16
        y += fonts.small.get_height() + 4
        y += fonts.small.get_height() + 12
        return y
