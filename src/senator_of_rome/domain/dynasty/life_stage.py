"""Life phases that drive turn length and action points."""

from __future__ import annotations

from enum import StrEnum


class LifeStage(StrEnum):
    """The three documented life phases."""

    CHILDHOOD = "childhood"
    CURSUS = "cursus"
    FULL = "full"
