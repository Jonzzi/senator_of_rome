"""Life phases that drive turn length and action points."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from senator_of_rome.core._validation import require_int


class LifeStage(StrEnum):
    """The three documented life phases."""

    CHILDHOOD = "childhood"
    CURSUS = "cursus"
    FULL = "full"


@dataclass(frozen=True, slots=True)
class LifeStagePolicy:
    """Age thresholds that map a character to a documented life phase.

    Thresholds are content, not code: they come from ``balance.yaml`` so a
    campaign can tune when a child enters the cursus honorum and when full
    political life begins.
    """

    childhood_max_age: int
    cursus_max_age: int

    def __post_init__(self) -> None:
        childhood = require_int(self.childhood_max_age, field="life_stage.childhood_max_age")
        cursus = require_int(self.cursus_max_age, field="life_stage.cursus_max_age")
        if childhood < 0:
            raise ValueError("life_stage.childhood_max_age must be non-negative")
        if cursus <= childhood:
            raise ValueError("life_stage.cursus_max_age must exceed childhood_max_age")
        object.__setattr__(self, "childhood_max_age", childhood)
        object.__setattr__(self, "cursus_max_age", cursus)

    def stage_for_age(self, age: int) -> LifeStage:
        """Return the life phase for a completed age in years."""
        years = require_int(age, field="age")
        if years < 0:
            raise ValueError(f"age must be non-negative, got {years}")
        if years <= self.childhood_max_age:
            return LifeStage.CHILDHOOD
        if years <= self.cursus_max_age:
            return LifeStage.CURSUS
        return LifeStage.FULL
