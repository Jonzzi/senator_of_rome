from __future__ import annotations

import pytest

from senator_of_rome.core.ids import CharacterId, GensId
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.dynasty.birth import BirthDate
from senator_of_rome.domain.dynasty.character import (
    Character,
    CharacterStatus,
    Sex,
)
from senator_of_rome.domain.dynasty.gens import Gens
from senator_of_rome.domain.dynasty.marriage import Marriage, MarriageStatus
from senator_of_rome.domain.dynasty.state import DynastyState

GENS_A = "test_gens_marriage_a"
GENS_B = "test_gens_marriage_b"


def _character(
    character_id: str,
    *,
    gens_id: str = GENS_A,
    sex: Sex = Sex.MALE,
    birth_year: int = -340,
    status: CharacterStatus | None = None,
    alive: bool = True,
    death_tick: int | None = None,
    father_id: str | None = None,
    mother_id: str | None = None,
    spouse_id: str | None = None,
    natal_gens_id: str | None = None,
    head_of_gens: bool = False,
    legitimate: bool = True,
    name_key: str | None = None,
) -> Character:
    return Character(
        id=CharacterId(character_id),
        gens_id=GensId(gens_id),
        birth=BirthDate(year=birth_year),
        sex=sex,
        father_id=None if father_id is None else CharacterId(father_id),
        mother_id=None if mother_id is None else CharacterId(mother_id),
        legitimate=legitimate,
        status=status,
        head_of_gens=head_of_gens,
        natal_gens_id=None if natal_gens_id is None else GensId(natal_gens_id),
        spouse_id=None if spouse_id is None else CharacterId(spouse_id),
        alive=alive,
        death_tick=None if death_tick is None else Tick(death_tick),
        name_key=name_key,
    )


def _dynasty(
    characters: list[Character],
    *,
    active_id: str | None = None,
    gens_ids: tuple[str, ...] = (GENS_A, GENS_B),
    marriages: dict[str, Marriage] | None = None,
    sequences: dict[str, int] | None = None,
) -> DynastyState:
    gens = {
        gens_id: Gens(id=GensId(gens_id), succession_law="agnatic_primogeniture")
        for gens_id in gens_ids
    }
    return DynastyState(
        active_character_id=CharacterId(characters[0].id if active_id is None else active_id),
        gens=gens,
        characters={character.id: character for character in characters},
        marriages={} if marriages is None else marriages,
        sequences={} if sequences is None else sequences,
    )


def test_marriage_validates_identity_dates_and_status() -> None:
    valid = Marriage(
        id="marriage_1",
        husband_id=CharacterId("husband"),
        wife_id=CharacterId("wife"),
        start_tick=Tick(24),
    )
    assert valid.is_active
    assert valid.end_tick is None

    widowed = Marriage(
        id="marriage_2",
        husband_id=CharacterId("husband"),
        wife_id=CharacterId("wife"),
        start_tick=Tick(24),
        end_tick=Tick(48),
        status=MarriageStatus.WIDOWED,
    )
    assert not widowed.is_active

    with pytest.raises(ValueError, match="lowercase snake_case"):
        Marriage("Bad-Id", CharacterId("a"), CharacterId("b"), Tick(0))
    with pytest.raises(ValueError, match="cannot marry themselves"):
        Marriage("marriage_1", CharacterId("same"), CharacterId("same"), Tick(0))
    with pytest.raises(ValueError, match="start_tick must be non-negative"):
        Marriage("marriage_1", CharacterId("a"), CharacterId("b"), Tick(-1))
    with pytest.raises(ValueError, match="cannot have an end tick"):
        Marriage(
            "marriage_1",
            CharacterId("a"),
            CharacterId("b"),
            Tick(0),
            end_tick=Tick(1),
        )
    with pytest.raises(ValueError, match="requires an end tick"):
        Marriage(
            "marriage_1",
            CharacterId("a"),
            CharacterId("b"),
            Tick(0),
            status=MarriageStatus.WIDOWED,
        )
    with pytest.raises(ValueError, match="must not precede start_tick"):
        Marriage(
            "marriage_1",
            CharacterId("a"),
            CharacterId("b"),
            Tick(10),
            end_tick=Tick(9),
            status=MarriageStatus.WIDOWED,
        )
    with pytest.raises(TypeError):
        Marriage(
            "marriage_1",
            CharacterId("a"),
            CharacterId("b"),
            Tick(0),
            status="active",  # type: ignore[arg-type]
        )


def test_add_marriage_moves_the_wife_and_records_the_history() -> None:
    dynasty = _dynasty(
        [
            _character("husband", status=CharacterStatus.SENATOR),
            _character(
                "wife",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                status=CharacterStatus.DAUGHTER,
            ),
        ]
    )

    marriage = dynasty.add_marriage("husband", "wife", 24)

    assert marriage == Marriage(
        id="marriage_1",
        husband_id=CharacterId("husband"),
        wife_id=CharacterId("wife"),
        start_tick=Tick(24),
    )
    assert dynasty.marriages == {"marriage_1": marriage}
    assert dynasty.sequences == {"marriage": 1}
    assert dynasty.marriage("marriage_1") is marriage
    assert dynasty.active_marriage_of("husband") == marriage
    assert dynasty.active_marriage_of("wife") == marriage
    assert dynasty.active_marriages_of_gens(GENS_A) == (marriage,)
    assert dynasty.active_marriages_of_gens(GENS_B) == ()

    husband = dynasty.character("husband")
    wife = dynasty.character("wife")
    assert husband.spouse_id == "wife"
    assert husband.gens_id == GENS_A
    assert husband.status is CharacterStatus.SENATOR
    assert wife.spouse_id == "husband"
    assert wife.gens_id == GENS_A
    assert wife.natal_gens_id == GENS_B
    assert wife.status is CharacterStatus.WIFE


def test_add_marriage_keeps_an_existing_natal_gens_and_increments_ids() -> None:
    dynasty = _dynasty(
        [
            _character("husband"),
            _character(
                "wife",
                sex=Sex.FEMALE,
                status=CharacterStatus.DAUGHTER,
                natal_gens_id=GENS_B,
            ),
            _character("husband_two", birth_year=-330),
            _character(
                "wife_two",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                status=CharacterStatus.DAUGHTER,
            ),
        ]
    )

    first = dynasty.add_marriage("husband", "wife", 10)
    second = dynasty.add_marriage("husband_two", "wife_two", 20)

    assert first.id == "marriage_1"
    assert second.id == "marriage_2"
    assert dynasty.sequences == {"marriage": 2}
    assert dynasty.character("wife").natal_gens_id == GENS_B
    assert dynasty.character("wife").gens_id == GENS_A
    assert dynasty.character("wife_two").natal_gens_id == GENS_B


def test_add_marriage_rejects_invalid_pairs_without_consuming_an_id() -> None:
    dynasty = _dynasty(
        [
            _character("husband"),
            _character("wife_one", sex=Sex.FEMALE, status=CharacterStatus.DAUGHTER),
            _character("wife_two", sex=Sex.FEMALE, status=CharacterStatus.DAUGHTER),
            _character("other_man"),
            _character("dead_man", alive=False, death_tick=5),
            _character("dead_woman", sex=Sex.FEMALE, alive=False, death_tick=5),
        ]
    )

    with pytest.raises(ValueError, match="both spouses must be alive"):
        dynasty.add_marriage("dead_man", "wife_one", 10)
    with pytest.raises(ValueError, match="both spouses must be alive"):
        dynasty.add_marriage("husband", "dead_woman", 10)
    with pytest.raises(ValueError, match="male husband and a female wife"):
        dynasty.add_marriage("wife_one", "husband", 10)
    with pytest.raises(ValueError, match="male husband and a female wife"):
        dynasty.add_marriage("husband", "other_man", 10)
    with pytest.raises(KeyError, match="unknown character"):
        dynasty.add_marriage("husband", "ghost", 10)

    assert dynasty.marriages == {}
    assert dynasty.sequences == {}

    first = dynasty.add_marriage("husband", "wife_one", 10)
    with pytest.raises(ValueError, match="'husband' is already married"):
        dynasty.add_marriage("husband", "wife_two", 12)
    with pytest.raises(ValueError, match="'wife_one' is already married"):
        dynasty.add_marriage("other_man", "wife_one", 12)

    assert first.id == "marriage_1"
    assert dynasty.sequences == {"marriage": 1}
    assert len(dynasty.marriages) == 1


def test_end_marriage_clears_links_and_marks_a_living_wife_as_widow() -> None:
    dynasty = _dynasty(
        [
            _character("husband", status=CharacterStatus.SENATOR),
            _character(
                "wife",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                status=CharacterStatus.DAUGHTER,
            ),
        ]
    )
    dynasty.add_marriage("husband", "wife", 24)

    ended = dynasty.end_marriage("marriage_1", 100)

    assert ended.status is MarriageStatus.WIDOWED
    assert ended.end_tick == 100
    assert not ended.is_active
    assert dynasty.marriage("marriage_1") == ended
    husband = dynasty.character("husband")
    wife = dynasty.character("wife")
    assert husband.spouse_id is None
    assert husband.alive
    assert husband.status is CharacterStatus.SENATOR
    assert wife.spouse_id is None
    assert wife.status is CharacterStatus.WIDOW
    assert wife.gens_id == GENS_A
    assert wife.natal_gens_id == GENS_B
    assert dynasty.active_marriage_of("husband") is None
    assert dynasty.active_marriages_of_gens(GENS_A) == ()

    again = dynasty.end_marriage("marriage_1", 200)
    assert again == ended

    with pytest.raises(KeyError, match="unknown marriage"):
        dynasty.end_marriage("marriage_missing", 200)


def test_end_marriage_does_not_rewrite_a_dead_wife_status() -> None:
    dynasty = _dynasty(
        [
            _character("husband"),
            _character("wife", sex=Sex.FEMALE, status=CharacterStatus.WIFE),
        ]
    )
    dynasty.add_marriage("husband", "wife", 0)
    dynasty.mark_dead("wife", 90)

    ended = dynasty.end_marriage("marriage_1", 100)

    assert ended.status is MarriageStatus.WIDOWED
    husband = dynasty.character("husband")
    wife = dynasty.character("wife")
    assert husband.spouse_id is None
    assert wife.spouse_id is None
    assert not wife.alive
    assert wife.status is CharacterStatus.WIFE


def test_end_marriages_of_ends_only_active_marriages() -> None:
    dynasty = _dynasty(
        [
            _character("husband"),
            _character(
                "wife_one",
                sex=Sex.FEMALE,
                status=CharacterStatus.DAUGHTER,
            ),
            _character(
                "wife_two",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                status=CharacterStatus.DAUGHTER,
            ),
        ]
    )
    first = dynasty.add_marriage("husband", "wife_one", 10)
    dynasty.end_marriage(first.id, 20)
    second = dynasty.add_marriage("husband", "wife_two", 30)

    dynasty.end_marriages_of("husband", 50)

    assert dynasty.marriage(first.id).end_tick == 20
    assert dynasty.marriage(second.id).status is MarriageStatus.WIDOWED
    assert dynasty.marriage(second.id).end_tick == 50
    assert dynasty.character("husband").spouse_id is None
    assert dynasty.character("wife_one").status is CharacterStatus.WIDOW
    assert dynasty.character("wife_two").status is CharacterStatus.WIDOW
    assert dynasty.active_marriages_of_gens(GENS_A) == ()


def test_children_of_marriage_filters_both_parents_and_sorts_by_birth() -> None:
    dynasty = _dynasty(
        [
            _character("husband", birth_year=-340),
            _character("wife", sex=Sex.FEMALE, status=CharacterStatus.WIFE, birth_year=-335),
            _character("other_mother", gens_id=GENS_B, sex=Sex.FEMALE, birth_year=-330),
            _character("other_father", gens_id=GENS_B, birth_year=-330),
            _character(
                "child_late",
                birth_year=-315,
                father_id="husband",
                mother_id="wife",
                status=CharacterStatus.CHILD,
            ),
            _character(
                "child_b",
                birth_year=-320,
                father_id="husband",
                mother_id="wife",
                status=CharacterStatus.CHILD,
            ),
            _character(
                "child_a",
                birth_year=-320,
                father_id="husband",
                mother_id="wife",
                status=CharacterStatus.CHILD,
            ),
            _character(
                "husband_child",
                birth_year=-325,
                father_id="husband",
                mother_id="other_mother",
                status=CharacterStatus.CHILD,
            ),
            _character(
                "wife_child",
                birth_year=-324,
                father_id="other_father",
                mother_id="wife",
                status=CharacterStatus.CHILD,
            ),
        ]
    )
    dynasty.add_marriage("husband", "wife", 0)
    marriage = dynasty.marriage("marriage_1")

    assert [child.id for child in dynasty.children_of_marriage(marriage)] == [
        "child_a",
        "child_b",
        "child_late",
    ]


def test_dynasty_rejects_unknown_or_non_mutual_spouse_links() -> None:
    man = _character("man", spouse_id="ghost")
    with pytest.raises(ValueError, match="unknown spouse"):
        _dynasty([man])

    man = _character("man", spouse_id="woman")
    woman = _character("woman", sex=Sex.FEMALE)
    with pytest.raises(ValueError, match="is not mutual"):
        _dynasty([man, woman])


def test_dynasty_rejects_same_sex_spouse_links() -> None:
    first = _character("man_one", spouse_id="man_two")
    second = _character("man_two", spouse_id="man_one")

    with pytest.raises(ValueError, match="must be opposite sex"):
        _dynasty([first, second])


def test_dynasty_rejects_invalid_marriage_records() -> None:
    man = _character("man")
    woman = _character("woman", sex=Sex.FEMALE)
    other_woman = _character("other_woman", gens_id=GENS_B, sex=Sex.FEMALE)

    unknown = Marriage("marriage_1", CharacterId("man"), CharacterId("ghost"), Tick(0))
    with pytest.raises(ValueError, match="unknown spouse"):
        _dynasty([man, woman], marriages={"marriage_1": unknown})

    wrong_husband = Marriage("marriage_1", CharacterId("woman"), CharacterId("man"), Tick(0))
    with pytest.raises(ValueError, match="husband must be male"):
        _dynasty([man, woman], marriages={"marriage_1": wrong_husband})

    wrong_wife = Marriage("marriage_1", CharacterId("man"), CharacterId("man_two"), Tick(0))
    other_man = _character("man_two")
    with pytest.raises(ValueError, match="wife must be female"):
        _dynasty(
            [man, woman, other_man],
            marriages={"marriage_1": wrong_wife},
        )

    across_gentes = Marriage("marriage_1", CharacterId("man"), CharacterId("other_woman"), Tick(0))
    with pytest.raises(ValueError, match="different gentes"):
        _dynasty(
            [man, woman, other_woman],
            marriages={"marriage_1": across_gentes},
        )

    unmirrored = Marriage("marriage_1", CharacterId("man"), CharacterId("woman"), Tick(0))
    with pytest.raises(ValueError, match="not mirrored"):
        _dynasty([man, woman], marriages={"marriage_1": unmirrored})

    with pytest.raises(ValueError, match="does not match marriage id"):
        _dynasty(
            [man, woman],
            marriages={
                "marriage_1": Marriage(
                    "marriage_2",
                    CharacterId("man"),
                    CharacterId("wife"),
                    Tick(0),
                )
            },
        )

    with pytest.raises(TypeError, match="Marriage"):
        _dynasty([man, woman], marriages={"marriage_1": "broken"})  # type: ignore[dict-item]
    with pytest.raises(TypeError, match="mapping"):
        _dynasty([man, woman], marriages=[])  # type: ignore[arg-type]


def test_dynasty_accepts_a_widowed_marriage_without_spouse_links() -> None:
    man = _character("man")
    woman = _character(
        "woman",
        sex=Sex.FEMALE,
        status=CharacterStatus.WIDOW,
        natal_gens_id=GENS_B,
    )
    widowed = Marriage(
        "marriage_1",
        CharacterId("man"),
        CharacterId("woman"),
        Tick(0),
        end_tick=Tick(10),
        status=MarriageStatus.WIDOWED,
    )

    dynasty = _dynasty([man, woman], marriages={"marriage_1": widowed})

    assert dynasty.marriage("marriage_1") == widowed
    assert dynasty.active_marriage_of("man") is None
    assert dynasty.active_marriage_of("woman") is None


def test_dynasty_rejects_invalid_sequences() -> None:
    man = _character("man")
    woman = _character("woman", sex=Sex.FEMALE)

    with pytest.raises(ValueError, match="must be non-negative"):
        _dynasty([man, woman], sequences={"marriage": -1})
    with pytest.raises(ValueError, match="lowercase snake_case"):
        _dynasty([man, woman], sequences={"Bad-Key": 1})
    with pytest.raises(TypeError, match="expected.*int|must be an int"):
        _dynasty([man, woman], sequences={"marriage": True})  # type: ignore[dict-item]
    with pytest.raises(TypeError, match="mapping"):
        _dynasty([man, woman], sequences=[])  # type: ignore[arg-type]


def test_ensure_head_of_gens_promotes_the_senior_living_legitimate_male() -> None:
    dynasty = _dynasty(
        [
            _character("active", birth_year=-340),
            _character("dead_head", birth_year=-400, alive=False, death_tick=5, head_of_gens=True),
            _character("older", birth_year=-360, head_of_gens=False),
            _character("younger", birth_year=-350, head_of_gens=False),
            _character("female", birth_year=-380, sex=Sex.FEMALE),
            _character("bastard", birth_year=-390, legitimate=False),
        ]
    )

    chosen = dynasty.ensure_head_of_gens(GENS_A)

    assert chosen is not None
    assert chosen.id == "older"
    assert dynasty.character("older").head_of_gens
    assert not dynasty.character("younger").head_of_gens
    assert not dynasty.character("dead_head").head_of_gens
    assert not dynasty.character("female").head_of_gens
    assert not dynasty.character("bastard").head_of_gens

    promoted = dynasty.set_head_of_gens(GENS_A, "younger")
    assert promoted.id == "younger"
    assert dynasty.character("younger").head_of_gens
    assert not dynasty.character("older").head_of_gens

    dynasty.mark_dead("younger", 100)
    replacement = dynasty.ensure_head_of_gens(GENS_A)
    assert replacement is not None
    assert replacement.id == "older"
    assert dynasty.character("older").head_of_gens


def test_ensure_head_of_gens_keeps_an_existing_single_head_and_returns_none_without_heirs() -> None:
    dynasty = _dynasty(
        [
            _character("head", birth_year=-340, head_of_gens=True),
            _character("younger", birth_year=-330),
        ]
    )
    assert dynasty.ensure_head_of_gens(GENS_A) == dynasty.character("head")
    assert not dynasty.character("younger").head_of_gens

    no_men = _dynasty(
        [
            _character("active", sex=Sex.FEMALE, birth_year=-340),
            _character("woman", sex=Sex.FEMALE, birth_year=-350),
            _character("dead_man", alive=False, death_tick=5, birth_year=-360),
            _character("bastard", legitimate=False, birth_year=-370),
        ],
        gens_ids=(GENS_A,),
    )
    assert no_men.ensure_head_of_gens(GENS_A) is None


def test_ensure_head_of_gens_resolves_multiple_heads_to_the_first_member() -> None:
    dynasty = _dynasty(
        [
            _character("active", birth_year=-340),
            _character("alpha", birth_year=-370, head_of_gens=True),
            _character("beta", birth_year=-380, head_of_gens=True),
        ]
    )

    chosen = dynasty.ensure_head_of_gens(GENS_A)

    assert chosen is not None
    assert chosen.id == "alpha"
    assert dynasty.character("alpha").head_of_gens
    assert not dynasty.character("beta").head_of_gens


def test_set_head_of_gens_rejects_ineligible_candidates() -> None:
    dynasty = _dynasty(
        [
            _character("active"),
            _character("another_gens", gens_id=GENS_B),
            _character("dead", alive=False, death_tick=5),
            _character("woman", sex=Sex.FEMALE),
            _character("bastard", legitimate=False),
        ]
    )

    with pytest.raises(ValueError, match="must belong to that gens"):
        dynasty.set_head_of_gens(GENS_A, "another_gens")
    with pytest.raises(ValueError, match="living legitimate male"):
        dynasty.set_head_of_gens(GENS_A, "dead")
    with pytest.raises(ValueError, match="living legitimate male"):
        dynasty.set_head_of_gens(GENS_A, "woman")
    with pytest.raises(ValueError, match="living legitimate male"):
        dynasty.set_head_of_gens(GENS_A, "bastard")


@pytest.mark.parametrize(
    "status",
    [CharacterStatus.WIFE, CharacterStatus.WIDOW, CharacterStatus.DAUGHTER],
)
def test_female_statuses_are_rejected_for_men(status: CharacterStatus) -> None:
    with pytest.raises(ValueError, match="require a female character"):
        _character("man", status=status)


@pytest.mark.parametrize("status", [CharacterStatus.SENATOR, CharacterStatus.EQUESTRIAN])
def test_male_statuses_are_rejected_for_women(status: CharacterStatus) -> None:
    with pytest.raises(ValueError, match="require a male character"):
        _character("woman", sex=Sex.FEMALE, status=status)


def test_widow_status_and_name_key_validation() -> None:
    assert CharacterStatus.WIDOW.value == "widow"
    widow = _character(
        "widow",
        sex=Sex.FEMALE,
        status=CharacterStatus.WIDOW,
        name_key="name.test_gens_marriage_b.female.prima",
    )
    assert widow.status is CharacterStatus.WIDOW
    assert widow.name_key == "name.test_gens_marriage_b.female.prima"

    for bad_key in ("", "Bad.Key", "name only", "name.Upper.case"):
        with pytest.raises(ValueError):
            _character("bad", name_key=bad_key)
    with pytest.raises(TypeError):
        _character("bad", name_key=1)  # type: ignore[arg-type]
