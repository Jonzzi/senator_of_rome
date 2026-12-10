"""Screens of the Pygame shell."""

from __future__ import annotations

from senator_of_rome.presentation.pygame_ui.screens.base import Screen, UiController
from senator_of_rome.presentation.pygame_ui.screens.desk import DeskScreen
from senator_of_rome.presentation.pygame_ui.screens.map import MapScreen
from senator_of_rome.presentation.pygame_ui.screens.start import StartScreen

__all__ = ["DeskScreen", "MapScreen", "Screen", "StartScreen", "UiController"]
