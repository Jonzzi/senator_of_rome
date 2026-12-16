"""Screens of the Pygame shell."""

from __future__ import annotations

from senator_of_rome.presentation.pygame_ui.screens.base import Screen, UiController
from senator_of_rome.presentation.pygame_ui.screens.desk import DeskScreen
from senator_of_rome.presentation.pygame_ui.screens.dynasty_select import (
    DynastySelectScreen,
)
from senator_of_rome.presentation.pygame_ui.screens.family import FamilyScreen
from senator_of_rome.presentation.pygame_ui.screens.map import MapScreen
from senator_of_rome.presentation.pygame_ui.screens.obligations import ObligationsScreen
from senator_of_rome.presentation.pygame_ui.screens.start import StartScreen

__all__ = [
    "DeskScreen",
    "DynastySelectScreen",
    "FamilyScreen",
    "MapScreen",
    "ObligationsScreen",
    "Screen",
    "StartScreen",
    "UiController",
]
