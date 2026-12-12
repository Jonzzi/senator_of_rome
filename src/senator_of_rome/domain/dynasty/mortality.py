"""Deterministic annual mortality for living characters."""

from __future__ import annotations

from senator_of_rome.core.ids import CharacterId
from senator_of_rome.core.rng import RngService
from senator_of_rome.core.time import CampaignCalendar, Tick
from senator_of_rome.domain.dynasty.character import Character
from senator_of_rome.domain.dynasty.rules import MortalityRules
from senator_of_rome.domain.dynasty.state import DynastyState

MORTALITY_STREAM = "lifecycle"
_ROLL_SCALE = 10_000


def is_birthday(character: Character, tick: Tick, calendar: CampaignCalendar) -> bool:
    """Return whether ``tick`` falls on the character's birth half-month."""
    date = calendar.to_date(tick)
    return date.month == character.birth.month and date.half == character.birth.half


def roll_deaths(
    dynasty: DynastyState,
    *,
    tick: Tick,
    calendar: CampaignCalendar,
    rng: RngService,
    rules: MortalityRules,
) -> tuple[CharacterId, ...]:
    """Return the characters who die at ``tick``.

    Mortality is rolled once per year, on the character's birth half-month.
    Characters are processed in stable id order so the named RNG stream does not
    depend on mapping insertion order.
    """
    year = calendar.to_date(tick).historical_year
    stream = rng.stream(MORTALITY_STREAM)
    doomed: list[CharacterId] = []
    for character in sorted(dynasty.characters.values(), key=lambda item: item.id):
        if not character.alive or not is_birthday(character, tick, calendar):
            continue
        age = character.age_at(year)
        risk = rules.annual_risk_per_10000(age)
        if risk >= _ROLL_SCALE or stream.randrange(_ROLL_SCALE) < risk:
            doomed.append(CharacterId(character.id))
    return tuple(doomed)
