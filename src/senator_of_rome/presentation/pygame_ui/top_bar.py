"""Shared campaign top bar: actor identity, date, turn and AP."""

from __future__ import annotations

import pygame

from senator_of_rome.presentation.pygame_ui.screens.base import UiController
from senator_of_rome.presentation.pygame_ui.text import draw_text_centered
from senator_of_rome.presentation.pygame_ui.theme import (
    MARGIN,
    SCREEN_WIDTH,
    TOP_BAR_HEIGHT,
)


def draw_top_bar(surface: pygame.Surface, controller: UiController) -> None:
    """Draw the top bar shared by the map and desk screens."""
    view = controller.view
    fonts = controller.fonts
    theme = controller.theme

    panel = pygame.Surface((SCREEN_WIDTH, TOP_BAR_HEIGHT), pygame.SRCALPHA)
    panel.fill(theme.panel)
    surface.blit(panel, (0, 0))
    pygame.draw.line(
        surface,
        theme.accent,
        (0, TOP_BAR_HEIGHT - 1),
        (SCREEN_WIDTH, TOP_BAR_HEIGHT - 1),
        1,
    )

    name = fonts.heading.render(
        controller.text("ui.topbar.identity").format(
            name=view.player_name,
            gens=view.gens_name,
        ),
        True,
        theme.text,
    )
    surface.blit(name, (MARGIN, 4))
    stage_label = (
        controller.text("ui.topbar.stage_age").format(
            stage=view.life_stage_name,
            age=view.player_age_label,
        )
        if view.player_age_label
        else view.life_stage_name
    )
    stage = fonts.small.render(stage_label, True, theme.text_muted)
    surface.blit(stage, (MARGIN, 40))

    draw_text_centered(
        surface,
        [view.date.label],
        fonts.body,
        theme.text,
        (SCREEN_WIDTH // 2, TOP_BAR_HEIGHT // 2),
    )

    status = controller.text("ui.topbar.status").format(
        turn=controller.text("ui.topbar.turn_format").format(
            label=view.turn_label,
            index=view.turn_index,
        ),
        phase=controller.text("ui.topbar.phase_format").format(phase=view.phase_name),
        ap=controller.text("ui.topbar.ap_format").format(
            label=view.ap_label,
            remaining=view.ap_remaining,
            total=view.ap_total,
        ),
    )
    status_image = fonts.small.render(status, True, theme.text)
    surface.blit(
        status_image,
        (
            SCREEN_WIDTH - MARGIN - status_image.get_width(),
            (TOP_BAR_HEIGHT - status_image.get_height()) // 2,
        ),
    )
