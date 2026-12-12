from __future__ import annotations

from dataclasses import replace

from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.ids import CharacterId, GensId
from senator_of_rome.core.rng import RngService
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.dynasty.birth import BirthDate
from senator_of_rome.domain.dynasty.character import Character
from senator_of_rome.domain.dynasty.gens import Gens
from senator_of_rome.domain.dynasty.mortality import is_birthday, roll_deaths
from senator_of_rome.domain.dynasty.rules import MortalityRules
from senator_of_rome.domain.dynasty.state import DynastyState

GENS_ID = "test_gens_mortality"


def _character(
    character_id: str,
    *,
    birth: BirthDate,
    alive: bool = True,
) -> Character:
    return Character(
        id=CharacterId(character_id),
        gens_id=GensId(GENS_ID),
        birth=birth,
        alive=alive,
    )


def _dynasty(characters: list[Character], active_id: str) -> DynastyState:
    return DynastyState(
        active_character_id=CharacterId(active_id),
        gens={GENS_ID: Gens(id=GensId(GENS_ID), succession_law="agnatic_primogeniture")},
        characters={character.id: character for character in characters},
    )


def _rules(**overrides: int) -> MortalityRules:
    values = {
        "child_max_age": 12,
        "child_annual_per_10000": 0,
        "adult_annual_per_10000": 0,
        "senior_age": 60,
        "senior_step_per_10000": 0,
        "max_age": 90,
    }
    values.update(overrides)
    return MortalityRules(**values)


def test_is_birthday_matches_the_character_birth_half_month(
    registry: ContentRegistry,
) -> None:
    calendar = registry.calendar_info.calendar
    date = calendar.to_date(Tick(0))
    character = _character(
        "character",
        birth=BirthDate(year=-340, month=date.month, half=date.half),
    )

    assert is_birthday(character, Tick(0), calendar)
    assert not is_birthday(character, Tick(1), calendar)
    assert not is_birthday(character, Tick(2), calendar)


def test_roll_deaths_only_rolls_living_characters_on_their_birthday(
    registry: ContentRegistry,
) -> None:
    calendar = registry.calendar_info.calendar
    start_year = calendar.to_date(Tick(0)).historical_year
    birth = BirthDate.from_age(start_year, 30)
    alive = _character("alive", birth=birth)
    dead = _character("dead", birth=birth, alive=False)
    dynasty = _dynasty([alive, dead], active_id="alive")
    rng = RngService(7)

    doomed = roll_deaths(
        dynasty,
        tick=Tick(0),
        calendar=calendar,
        rng=rng,
        rules=_rules(adult_annual_per_10000=10_000),
    )

    assert doomed == ("alive",)


def test_roll_deaths_skips_characters_whose_birthday_is_not_now(
    registry: ContentRegistry,
) -> None:
    calendar = registry.calendar_info.calendar
    start_year = calendar.to_date(Tick(0)).historical_year
    birthday = BirthDate.from_age(start_year, 40)
    current = calendar.to_date(Tick(0))
    other_month = replace(birthday, month=1, half=0)
    if (other_month.month, other_month.half) == (current.month, current.half):
        other_month = replace(birthday, month=1, half=1)
    character = _character("character", birth=other_month)
    dynasty = _dynasty([character], active_id="character")

    doomed = roll_deaths(
        dynasty,
        tick=Tick(0),
        calendar=calendar,
        rng=RngService(7),
        rules=_rules(adult_annual_per_10000=10_000),
    )

    assert doomed == ()


def test_zero_risk_never_kills(registry: ContentRegistry) -> None:
    calendar = registry.calendar_info.calendar
    start_year = calendar.to_date(Tick(0)).historical_year
    character = _character(
        "character",
        birth=BirthDate.from_age(start_year, 30),
    )
    dynasty = _dynasty([character], active_id="character")

    doomed = roll_deaths(
        dynasty,
        tick=Tick(0),
        calendar=calendar,
        rng=RngService(7),
        rules=_rules(adult_annual_per_10000=0),
    )

    assert doomed == ()


def test_roll_deaths_is_independent_of_mapping_insertion_order(
    registry: ContentRegistry,
) -> None:
    calendar = registry.calendar_info.calendar
    start_year = calendar.to_date(Tick(0)).historical_year
    birth = BirthDate.from_age(start_year, 35)
    first = _character("alpha", birth=birth)
    second = _character("beta", birth=birth)
    third = _character("gamma", birth=birth)
    forward = _dynasty([first, second, third], active_id="alpha")
    backward = _dynasty([third, second, first], active_id="alpha")
    rules = _rules(adult_annual_per_10000=5_000)

    forward_doomed = roll_deaths(
        forward,
        tick=Tick(0),
        calendar=calendar,
        rng=RngService(19),
        rules=rules,
    )
    backward_doomed = roll_deaths(
        backward,
        tick=Tick(0),
        calendar=calendar,
        rng=RngService(19),
        rules=rules,
    )

    assert forward_doomed == backward_doomed
    assert forward_doomed == tuple(sorted(forward_doomed))


def test_senior_risk_grows_with_age() -> None:
    rules = _rules(adult_annual_per_10000=100, senior_step_per_10000=50)

    assert rules.annual_risk_per_10000(40) == 100
    assert rules.annual_risk_per_10000(70) == 600
    assert rules.annual_risk_per_10000(90) == 10_000
