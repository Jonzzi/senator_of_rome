"""Pygame renderer for the schematic map view.

This module is the only map-related code allowed to import ``pygame``.  It
never reads content, scenarios or domain state: everything it draws arrives in a
:class:`~senator_of_rome.application.views.map_view.MapView`.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from senator_of_rome.application.views.map_view import MapProvinceView, MapView
from senator_of_rome.presentation.pygame_ui.text import draw_text_centered, wrap_text


@dataclass(frozen=True, slots=True)
class MapTheme:
    """Visual constants for the map screen."""

    sea: str = "#16232f"
    sea_deep: str = "#0e1822"
    province_outline: str = "#211b16"
    route: str = "#5d829b"
    port: str = "#d9c9a3"
    text: str = "#f3ead8"
    text_muted: str = "#aec5d4"
    panel: tuple[int, int, int, int] = (12, 20, 28, 210)
    contested: str = "#f0c419"
    highlight: str = "#f0c419"


class MapRenderer:
    """Draw a :class:`MapView` onto a Pygame surface."""

    def __init__(self, theme: MapTheme | None = None) -> None:
        self.theme = theme or MapTheme()

    def render(
        self,
        surface: pygame.Surface,
        view: MapView,
        *,
        title_font: pygame.font.Font,
        label_font: pygame.font.Font,
        small_font: pygame.font.Font,
        show_title: bool = True,
        show_legend: bool = True,
        highlight_province: str | None = None,
    ) -> None:
        """Render ``view`` without mutating it or any game state."""
        if surface.get_size() != (view.width, view.height):
            raise ValueError(
                f"surface must be {view.width}x{view.height}, got {surface.get_size()}"
            )
        surface.fill(self.theme.sea)

        self._draw_routes(surface, view)
        for province in view.provinces:
            self._draw_province(surface, province)
        self._draw_ports(surface, view)
        for province in view.provinces:
            self._draw_province_label(surface, province, small_font)
        for sea in view.seas:
            lines = wrap_text(sea.name, label_font, 150)
            draw_text_centered(
                surface,
                lines,
                label_font,
                self.theme.text_muted,
                sea.label_position,
            )
        if highlight_province is not None:
            self._draw_highlight(surface, view, highlight_province)
        if show_title:
            self._draw_title(surface, view, title_font)
        if show_legend:
            self._draw_legend(surface, view, small_font)

    def _draw_routes(self, surface: pygame.Surface, view: MapView) -> None:
        for route in view.routes:
            pygame.draw.line(
                surface,
                self.theme.route,
                route.source_position,
                route.target_position,
                1,
            )

    def _draw_province(self, surface: pygame.Surface, province: MapProvinceView) -> None:
        pygame.draw.polygon(surface, province.color, province.polygon)
        outline = self.theme.province_outline
        width = 2 if province.edge else 1
        pygame.draw.polygon(surface, outline, province.polygon, width)
        if province.owner_color is not None:
            pygame.draw.polygon(surface, province.owner_color, province.polygon, 3)

    def _draw_ports(self, surface: pygame.Surface, view: MapView) -> None:
        for province in view.provinces:
            if province.port_position is not None:
                pygame.draw.circle(surface, self.theme.port, province.port_position, 3)
        for route in view.routes:
            pygame.draw.circle(surface, self.theme.route, route.source_position, 2)
            pygame.draw.circle(surface, self.theme.route, route.target_position, 2)

    def _draw_province_label(
        self,
        surface: pygame.Surface,
        province: MapProvinceView,
        font: pygame.font.Font,
    ) -> None:
        xs = [point[0] for point in province.polygon]
        max_width = max(60, max(xs) - min(xs) - 6)
        lines = wrap_text(province.name, font, min(max_width, 170))
        draw_text_centered(
            surface,
            lines,
            font,
            self.theme.text,
            province.label_position,
        )
        if province.contested:
            x, y = province.label_position
            pygame.draw.circle(surface, self.theme.contested, (x + 10, y - 16), 3)

    def _draw_highlight(
        self,
        surface: pygame.Surface,
        view: MapView,
        province_id: str,
    ) -> None:
        for province in view.provinces:
            if province.id != province_id:
                continue
            pygame.draw.polygon(surface, self.theme.highlight, province.polygon, 4)
            return

    def _draw_title(
        self,
        surface: pygame.Surface,
        view: MapView,
        font: pygame.font.Font,
    ) -> None:
        image = font.render(view.title, True, self.theme.text)
        panel = pygame.Surface(
            (image.get_width() + 24, image.get_height() + 14),
            pygame.SRCALPHA,
        )
        panel.fill(self.theme.panel)
        surface.blit(panel, (16, 14))
        surface.blit(image, (28, 21))

    def _draw_legend(
        self,
        surface: pygame.Surface,
        view: MapView,
        font: pygame.font.Font,
    ) -> None:
        if not view.regions:
            return
        row_height = font.get_height() + 6
        note_height = font.get_height() + 8
        width = 260
        height = (
            row_height * len(view.regions)
            + 18
            + (note_height * len(view.legend_notes) + 10 if view.legend_notes else 0)
        )
        top = view.height - height - 20
        panel = pygame.Surface((width, height), pygame.SRCALPHA)
        panel.fill(self.theme.panel)
        surface.blit(panel, (20, top))
        for index, region in enumerate(view.regions):
            y = top + 9 + index * row_height
            pygame.draw.rect(surface, region.color, (32, y + 2, 14, 14))
            image = font.render(region.name, True, self.theme.text)
            surface.blit(image, (54, y))

        if not view.legend_notes:
            return
        notes_top = top + 9 + row_height * len(view.regions) + 4
        pygame.draw.line(
            surface,
            self.theme.text_muted,
            (32, notes_top),
            (width + 4, notes_top),
            1,
        )
        for index, note in enumerate(view.legend_notes):
            y = notes_top + 8 + index * note_height
            if note.kind == "contested":
                pygame.draw.circle(surface, self.theme.contested, (39, y + 7), 4)
            else:
                pygame.draw.rect(
                    surface,
                    self.theme.route,
                    (32, y + 1, 14, 13),
                    2,
                )
            image = font.render(note.text, True, self.theme.text_muted)
            surface.blit(image, (54, y))
