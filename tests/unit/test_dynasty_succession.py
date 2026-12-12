from __future__ import annotations

from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.ids import CharacterId, GensId
from senator_of_rome.domain.dynasty.birth import BirthDate
from senator_of_rome.domain.dynasty.character import Character, Personality, Sex
from senator_of_rome.domain.dynasty.gens import Gens
from senator_of_rome.domain.dynasty.state import DynastyState
from senator_of_rome.domain.dynasty.succession import (
    legal_heir,
    resentment_for,
    resolve_heir,
)
from senator_of_rome.domain.dynasty.will import Will

GENS_ID = "test_gens_succession"
OTHER_GENS_ID = "test_gens_other"


def _character(
    character_id: str,
    *,
    birth_year: int,
    father: str | None = None,
    sex: Sex = Sex.MALE,
    legitimate: bool = True,
    alive: bool = True,
    ambition: int = 50,
    loyalty: int = 50,
    bond: int = 50,
    gens_id: str = GENS_ID,
) -> Character:
    return Character(
        id=CharacterId(character_id),
        gens_id=GensId(gens_id),
        birth=BirthDate(year=birth_year),
        sex=sex,
        father_id=None if father is None else CharacterId(father),
        legitimate=legitimate,
        personality=Personality(ambition=ambition, loyalty=loyalty, bond=bond),
        alive=alive,
    )


def _dynasty(
    characters: list[Character],
    *,
    active_id: str,
    wills: tuple[Will, ...] = (),
    extra_gens: tuple[Gens, ...] = (),
) -> DynastyState:
    gens = {GENS_ID: Gens(id=GensId(GENS_ID), succession_law="agnatic_primogeniture")}
    for extra in extra_gens:
        gens[extra.id] = extra
    return DynastyState(
        active_character_id=CharacterId(active_id),
        gens=gens,
        characters={character.id: character for character in characters},
        wills={will.id: will for will in wills},
    )


def test_primogeniture_prefers_the_son_of_a_dead_elder_son() -> None:
    pater = _character("pater", birth_year=-400, alive=False)
    elder = _character("elder", birth_year=-380, father="pater", alive=False)
    elder_son = _character("elder_son", birth_year=-355, father="elder")
    younger = _character("younger", birth_year=-375, father="pater")
    daughter = _character("daughter", birth_year=-370, father="pater", sex=Sex.FEMALE)
    dynasty = _dynasty(
        [pater, elder, elder_son, younger, daughter],
        active_id="younger",
    )

    assert legal_heir(dynasty, "pater") == "elder_son"


def test_women_and_illegitimate_sons_do_not_inherit() -> None:
    pater = _character("pater", birth_year=-400, alive=False)
    daughter = _character("daughter", birth_year=-370, father="pater", sex=Sex.FEMALE)
    bastard = _character("bastard", birth_year=-365, father="pater", legitimate=False)
    dynasty = _dynasty([pater, daughter, bastard], active_id="daughter")

    assert legal_heir(dynasty, "pater") is None


def test_nearest_agnate_inherits_when_there_are_no_descendants() -> None:
    grandfather = _character("grandfather", birth_year=-430, alive=False)
    pater = _character("pater", birth_year=-400, father="grandfather", alive=False)
    uncle = _character("uncle", birth_year=-395, father="grandfather")
    cousin = _character("cousin", birth_year=-370, father="uncle")
    dynasty = _dynasty(
        [grandfather, pater, uncle, cousin],
        active_id="uncle",
    )

    assert legal_heir(dynasty, "pater") == "uncle"


def test_unrelated_branch_falls_back_to_the_oldest_living_agnate() -> None:
    deceased = _character("deceased", birth_year=-400, alive=False)
    older = _character("older", birth_year=-390)
    younger = _character("younger", birth_year=-380)
    dynasty = _dynasty([deceased, older, younger], active_id="older")

    assert legal_heir(dynasty, "deceased") == "older"


def test_will_overrides_the_law_and_reports_the_bypassed_heir() -> None:
    pater = _character("pater", birth_year=-400, alive=False)
    elder = _character("elder", birth_year=-380, father="pater")
    younger = _character("younger", birth_year=-375, father="pater")
    will = Will(
        id="will_pater",
        testator_id=CharacterId("pater"),
        heir_id=CharacterId("younger"),
        written_tick=0,
    )
    dynasty = _dynasty(
        [pater, elder, younger],
        active_id="elder",
        wills=(will,),
    )

    resolution = resolve_heir(dynasty, "pater")

    assert resolution is not None
    assert resolution.heir_id == "younger"
    assert resolution.via_will
    assert resolution.bypassed == ("elder",)


def test_will_naming_a_dead_heir_falls_back_to_the_law() -> None:
    pater = _character("pater", birth_year=-400, alive=False)
    elder = _character("elder", birth_year=-380, father="pater", alive=False)
    younger = _character("younger", birth_year=-375, father="pater")
    will = Will(
        id="will_pater",
        testator_id=CharacterId("pater"),
        heir_id=CharacterId("elder"),
        written_tick=0,
    )
    dynasty = _dynasty(
        [pater, elder, younger],
        active_id="younger",
        wills=(will,),
    )

    resolution = resolve_heir(dynasty, "pater")

    assert resolution is not None
    assert resolution.heir_id == "younger"
    assert not resolution.via_will
    assert resolution.bypassed == ()


def test_will_naming_an_outsider_falls_back_to_the_law() -> None:
    pater = _character("pater", birth_year=-400, alive=False)
    younger = _character("younger", birth_year=-375, father="pater")
    outsider = _character(
        "outsider",
        birth_year=-350,
        gens_id=OTHER_GENS_ID,
    )
    other_gens = Gens(id=GensId(OTHER_GENS_ID), succession_law="agnatic_primogeniture")
    will = Will(
        id="will_pater",
        testator_id=CharacterId("pater"),
        heir_id=CharacterId("outsider"),
        written_tick=0,
    )
    dynasty = _dynasty(
        [pater, younger, outsider],
        active_id="younger",
        wills=(will,),
        extra_gens=(other_gens,),
    )

    resolution = resolve_heir(dynasty, "pater")

    assert resolution is not None
    assert resolution.heir_id == "younger"
    assert not resolution.via_will


def test_set_will_replaces_the_previous_testament() -> None:
    pater = _character("pater", birth_year=-400)
    elder = _character("elder", birth_year=-380, father="pater")
    younger = _character("younger", birth_year=-375, father="pater")
    dynasty = _dynasty([pater, elder, younger], active_id="pater")

    dynasty.set_will(
        Will(
            id="will_pater",
            testator_id=CharacterId("pater"),
            heir_id=CharacterId("elder"),
            written_tick=0,
        )
    )
    dynasty.set_will(
        Will(
            id="will_pater",
            testator_id=CharacterId("pater"),
            heir_id=CharacterId("younger"),
            written_tick=1,
        )
    )

    will = dynasty.will_of("pater")
    assert will is not None
    assert will.heir_id == "younger"
    assert len(dynasty.wills) == 1


def test_resentment_is_weighted_and_clamped(registry: ContentRegistry) -> None:
    rules = registry.dynasty_rules.succession

    ambitious = resentment_for(Personality(ambition=100, loyalty=0, bond=0), rules)
    loyal = resentment_for(Personality(ambition=0, loyalty=100, bond=100), rules)

    expected = (
        rules.resentment_base
        + 100 * rules.ambition_weight_percent // 100
        - 0 * rules.loyalty_weight_percent // 100
        - 0 * rules.bond_weight_percent // 100
    )
    assert ambitious == expected
    assert 0 <= ambitious <= 100
    assert loyal == 0
