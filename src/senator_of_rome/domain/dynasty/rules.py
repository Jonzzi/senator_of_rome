"""Rules for lifecycle and succession, loaded from balance content."""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.core._validation import require_int
from senator_of_rome.domain.dynasty.life_stage import LifeStagePolicy


@dataclass(frozen=True, slots=True)
class MortalityRules:
    """Annual mortality coefficients for one living character.

    Probabilities are integer parts per ten thousand so the simulation never
    depends on floating-point rounding.
    """

    child_max_age: int
    child_annual_per_10000: int
    adult_annual_per_10000: int
    senior_age: int
    senior_step_per_10000: int
    max_age: int

    def __post_init__(self) -> None:
        for name, value in (
            ("child_max_age", self.child_max_age),
            ("child_annual_per_10000", self.child_annual_per_10000),
            ("adult_annual_per_10000", self.adult_annual_per_10000),
            ("senior_age", self.senior_age),
            ("senior_step_per_10000", self.senior_step_per_10000),
            ("max_age", self.max_age),
        ):
            number = require_int(value, field=f"mortality.{name}")
            if number < 0:
                raise ValueError(f"mortality.{name} must be non-negative, got {number}")
        if self.max_age <= self.senior_age:
            raise ValueError("mortality.max_age must exceed senior_age")
        for name in (
            "child_annual_per_10000",
            "adult_annual_per_10000",
            "senior_step_per_10000",
        ):
            if getattr(self, name) > 10_000:
                raise ValueError(f"mortality.{name} must not exceed 10000")

    def annual_risk_per_10000(self, age: int) -> int:
        """Return one character's annual death chance as parts per ten thousand."""
        years = require_int(age, field="age")
        if years < 0:
            raise ValueError(f"age must be non-negative, got {years}")
        if years >= self.max_age:
            return 10_000
        if years <= self.child_max_age:
            return self.child_annual_per_10000
        risk = self.adult_annual_per_10000
        if years > self.senior_age:
            risk += (years - self.senior_age) * self.senior_step_per_10000
        return min(10_000, risk)


@dataclass(frozen=True, slots=True)
class SuccessionRules:
    """How strongly a bypassed relative resents a will and when it becomes rivalry."""

    resentment_base: int
    ambition_weight_percent: int
    loyalty_weight_percent: int
    bond_weight_percent: int
    rivalry_threshold: int
    will_cost_ap: int

    def __post_init__(self) -> None:
        for name in (
            "resentment_base",
            "ambition_weight_percent",
            "loyalty_weight_percent",
            "bond_weight_percent",
            "rivalry_threshold",
            "will_cost_ap",
        ):
            value = require_int(getattr(self, name), field=f"succession.{name}")
            if value < 0:
                raise ValueError(f"succession.{name} must be non-negative, got {value}")
        if self.rivalry_threshold > 100:
            raise ValueError("succession.rivalry_threshold must not exceed 100")


@dataclass(frozen=True, slots=True)
class DemographyRules:
    """Marriage, fertility and naming coefficients for procedural demography.

    Probabilities are integer parts per ten thousand, matching the mortality
    rules and keeping the simulation free of floating-point rounding.
    """

    male_marriage_age: int
    female_marriage_age: int
    max_fertility_age: int
    max_active_marriages_per_gens: int
    marriage_chance_per_10000: int
    birth_chance_per_10000: int
    max_children_per_marriage: int
    min_birth_spacing_years: int
    male_birth_per_10000: int
    max_spouse_age_gap: int
    external_bride_min_age: int
    external_bride_max_age: int
    trait_count_max: int

    def __post_init__(self) -> None:
        for name in (
            "male_marriage_age",
            "female_marriage_age",
            "max_fertility_age",
            "max_active_marriages_per_gens",
            "marriage_chance_per_10000",
            "birth_chance_per_10000",
            "max_children_per_marriage",
            "min_birth_spacing_years",
            "male_birth_per_10000",
            "max_spouse_age_gap",
            "external_bride_min_age",
            "external_bride_max_age",
            "trait_count_max",
        ):
            value = require_int(getattr(self, name), field=f"demography.{name}")
            if value < 0:
                raise ValueError(f"demography.{name} must be non-negative, got {value}")
        if self.max_fertility_age < self.female_marriage_age:
            raise ValueError("demography.max_fertility_age must not be below female_marriage_age")
        if self.max_active_marriages_per_gens < 1:
            raise ValueError("demography.max_active_marriages_per_gens must be positive")
        if self.max_children_per_marriage < 1:
            raise ValueError("demography.max_children_per_marriage must be positive")
        for name in (
            "marriage_chance_per_10000",
            "birth_chance_per_10000",
            "male_birth_per_10000",
        ):
            if getattr(self, name) > 10_000:
                raise ValueError(f"demography.{name} must not exceed 10000")
        if self.external_bride_min_age > self.external_bride_max_age:
            raise ValueError("demography.external_bride_min_age exceeds external_bride_max_age")
        if self.external_bride_min_age < self.female_marriage_age:
            raise ValueError(
                "demography.external_bride_min_age must not be below female_marriage_age"
            )


@dataclass(frozen=True, slots=True)
class DynastyRules:
    """All dynasty coefficients: life phases, mortality, succession and demography."""

    life_stage: LifeStagePolicy
    mortality: MortalityRules
    succession: SuccessionRules
    demography: DemographyRules

    def __post_init__(self) -> None:
        if not isinstance(self.life_stage, LifeStagePolicy):
            raise TypeError("dynasty.life_stage must be a LifeStagePolicy")
        if not isinstance(self.mortality, MortalityRules):
            raise TypeError("dynasty.mortality must be MortalityRules")
        if not isinstance(self.succession, SuccessionRules):
            raise TypeError("dynasty.succession must be SuccessionRules")
        if not isinstance(self.demography, DemographyRules):
            raise TypeError("dynasty.demography must be DemographyRules")
