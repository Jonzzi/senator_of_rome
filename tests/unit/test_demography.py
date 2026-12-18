from __future__ import annotations

from dataclasses import replace

import pytest

from senator_of_rome.application.resolvers.demography import (
    DEMOGRAPHY_STREAM,
    run_demography,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.ids import CampaignId, CharacterId, GensId, ScenarioId
from senator_of_rome.core.rng import RngService
from senator_of_rome.core.serialization import state_hash
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.campaign.meta import CampaignMeta
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.dynasty.birth import BirthDate
from senator_of_rome.domain.dynasty.character import (
    Character,
    CharacterStatus,
    Sex,
)
from senator_of_rome.domain.dynasty.gens import Gens
from senator_of_rome.domain.dynasty.marriage import MarriageStatus
from senator_of_rome.domain.dynasty.rules import DemographyRules
from senator_of_rome.domain.dynasty.state import DynastyState
from senator_of_rome.domain.endgame.chronicle import ChronicleState
from senator_of_rome.domain.endgame.state import EndgameState
from senator_of_rome.domain.information.state import InformationState, KnowledgeState
from senator_of_rome.domain.obligations.state import ObligationsState
from senator_of_rome.domain.time.turn import Phase, TurnState
from senator_of_rome.domain.world.state import WorldState

GENS_A = "test_gens_valeria"
GENS_B = "test_gens_cornelia"


def _character(
    character_id: str,
    *,
    gens_id: str = GENS_A,
    sex: Sex = Sex.MALE,
    birth_year: int = -340,
    birth_month: int = 1,
    birth_half: int = 0,
    status: CharacterStatus | None = None,
    alive: bool = True,
    death_tick: int | None = None,
    father_id: str | None = None,
    mother_id: str | None = None,
    spouse_id: str | None = None,
    legitimate: bool = True,
    head_of_gens: bool = False,
    name_key: str | None = None,
) -> Character:
    return Character(
        id=CharacterId(character_id),
        gens_id=GensId(gens_id),
        birth=BirthDate(year=birth_year, month=birth_month, half=birth_half),
        sex=sex,
        father_id=None if father_id is None else CharacterId(father_id),
        mother_id=None if mother_id is None else CharacterId(mother_id),
        legitimate=legitimate,
        status=status,
        head_of_gens=head_of_gens,
        spouse_id=None if spouse_id is None else CharacterId(spouse_id),
        alive=alive,
        death_tick=None if death_tick is None else Tick(death_tick),
        name_key=name_key,
    )


def _state(
    characters: list[Character],
    *,
    gens_ids: tuple[str, ...] = (GENS_A, GENS_B),
    active_id: str | None = None,
    tick: int = 24,
    created_tick: int = 0,
) -> CampaignState:
    dynasty = DynastyState(
        active_character_id=CharacterId(characters[0].id if active_id is None else active_id),
        gens={
            gens_id: Gens(id=GensId(gens_id), succession_law="agnatic_primogeniture")
            for gens_id in gens_ids
        },
        characters={character.id: character for character in characters},
    )
    actor_id = dynasty.active_character_id
    return CampaignState(
        meta=CampaignMeta(
            campaign_id=CampaignId("campaign_test"),
            campaign_seed=42,
            scenario_id=ScenarioId("start_300bc"),
            content_version="0.1.0",
            schema_version=6,
            created_tick=Tick(created_tick),
        ),
        tick=Tick(tick),
        turn=TurnState(
            index=0,
            phase=Phase.LETTERS,
            ap_total=3,
            ap_remaining=3,
            span_ticks=1,
        ),
        rng_streams=(),
        world=WorldState(controllers={"latium": "rome"}),
        dynasty=dynasty,
        information=InformationState(
            knowledge={
                actor_id: KnowledgeState(
                    actor_id=actor_id,
                    known_provinces=(),
                    perceived_owners={},
                )
            }
        ),
        obligations=ObligationsState(),
        chronicle=ChronicleState(),
        endgame=EndgameState(),
    )


def _rules(registry: ContentRegistry, **changes: object) -> DemographyRules:
    return replace(registry.dynasty_rules.demography, **changes)


def _run(
    registry: ContentRegistry,
    state: CampaignState,
    *,
    tick: int,
    rules: DemographyRules | None = None,
    rng: RngService | None = None,
) -> RngService:
    service = RngService(42) if rng is None else rng
    state.tick = Tick(tick)
    run_demography(
        state,
        tick=Tick(tick),
        calendar=registry.calendar_info.calendar,
        rng=service,
        content=registry,
        rules=registry.dynasty_rules.demography if rules is None else rules,
        life_stage=registry.dynasty_rules.life_stage,
    )
    return service


def _married_couple(
    *,
    tick: int = 24,
    created_tick: int = 0,
    wife_birth_year: int = -320,
    wife_birth_month: int = 1,
    wife_birth_half: int = 0,
    husband_birth_year: int = -350,
    children: tuple[Character, ...] = (),
) -> CampaignState:
    husband = _character(
        "husband",
        gens_id=GENS_A,
        birth_year=husband_birth_year,
        status=CharacterStatus.SENATOR,
        head_of_gens=True,
    )
    wife = _character(
        "wife",
        gens_id=GENS_B,
        sex=Sex.FEMALE,
        birth_year=wife_birth_year,
        birth_month=wife_birth_month,
        birth_half=wife_birth_half,
        status=CharacterStatus.DAUGHTER,
    )
    state = _state(
        [husband, wife, *children],
        tick=tick,
        created_tick=created_tick,
    )
    state.dynasty.add_marriage("husband", "wife", 0)
    return state


def _birth_entry_count(state: CampaignState) -> int:
    return sum(1 for entry in state.chronicle.entries if entry.event_type == "birth")


def test_children_grow_up_on_their_created_tick(registry: ContentRegistry) -> None:
    state = _state(
        [
            _character(
                "active",
                birth_year=-340,
                status=CharacterStatus.SENATOR,
                head_of_gens=True,
            ),
            _character("boy", birth_year=-317, status=CharacterStatus.CHILD),
            _character(
                "girl",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                birth_year=-317,
                status=CharacterStatus.CHILD,
            ),
            _character("young", birth_year=-316, status=CharacterStatus.CHILD),
            _character(
                "dead_boy",
                birth_year=-330,
                status=CharacterStatus.CHILD,
                alive=False,
                death_tick=0,
            ),
            _character(
                "adult",
                gens_id=GENS_B,
                birth_year=-340,
                status=CharacterStatus.EQUESTRIAN,
            ),
        ],
        tick=0,
        created_tick=0,
    )

    _run(registry, state, tick=0)

    assert state.dynasty.character("boy").status is CharacterStatus.EQUESTRIAN
    assert state.dynasty.character("girl").status is CharacterStatus.DAUGHTER
    assert state.dynasty.character("young").status is CharacterStatus.CHILD
    assert state.dynasty.character("dead_boy").status is CharacterStatus.CHILD
    assert state.dynasty.character("adult").status is CharacterStatus.EQUESTRIAN


def test_demography_promotes_heads_for_every_gens(registry: ContentRegistry) -> None:
    state = _state(
        [
            _character("active", birth_year=-340, status=CharacterStatus.SENATOR),
            _character(
                "dead_head_a",
                birth_year=-400,
                alive=False,
                death_tick=5,
                head_of_gens=True,
            ),
            _character("heir_a", birth_year=-360, status=CharacterStatus.SENATOR),
            _character(
                "dead_head_b",
                gens_id=GENS_B,
                birth_year=-400,
                alive=False,
                death_tick=5,
                head_of_gens=True,
            ),
            _character(
                "heir_b",
                gens_id=GENS_B,
                birth_year=-350,
                status=CharacterStatus.EQUESTRIAN,
            ),
        ],
        tick=0,
        created_tick=0,
    )

    _run(registry, state, tick=0)

    assert state.dynasty.character("heir_a").head_of_gens
    assert state.dynasty.character("heir_b").head_of_gens
    assert not state.dynasty.character("dead_head_a").head_of_gens
    assert not state.dynasty.character("dead_head_b").head_of_gens


def test_created_tick_skips_annual_births_and_marriages(registry: ContentRegistry) -> None:
    state = _state(
        [
            _character(
                "husband",
                birth_year=-350,
                status=CharacterStatus.SENATOR,
                head_of_gens=True,
            ),
            _character(
                "wife",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                birth_year=-320,
                status=CharacterStatus.DAUGHTER,
            ),
            _character(
                "single",
                birth_year=-320,
                status=CharacterStatus.EQUESTRIAN,
            ),
        ],
        tick=0,
        created_tick=0,
    )
    state.dynasty.add_marriage("husband", "wife", 0)
    rules = _rules(
        registry,
        birth_chance_per_10000=10_000,
        marriage_chance_per_10000=10_000,
    )
    before_ids = set(state.dynasty.characters)
    before_sequences = dict(state.dynasty.sequences)

    _run(registry, state, tick=0, rules=rules)

    assert set(state.dynasty.characters) == before_ids
    assert state.dynasty.sequences == before_sequences
    assert state.chronicle.entries == ()

    state.meta = replace(state.meta, created_tick=Tick(0))
    _run(registry, state, tick=24, rules=rules)

    assert len(state.dynasty.characters) > len(before_ids)
    assert _birth_entry_count(state) == 1
    assert any(entry.event_type == "marriage" for entry in state.chronicle.entries)


def test_annual_birth_uses_the_husband_gens_and_records_a_chronicle_entry(
    registry: ContentRegistry,
) -> None:
    state = _married_couple()
    rules = _rules(registry, birth_chance_per_10000=10_000, marriage_chance_per_10000=0)
    rng = RngService(42)

    _run(registry, state, tick=24, rules=rules, rng=rng)

    child_id = "char_1"
    assert child_id in state.dynasty.characters
    child = state.dynasty.character(child_id)
    assert child.gens_id == GENS_A
    assert child.birth == BirthDate(year=-299, month=1, half=0)
    assert child.sex in (Sex.MALE, Sex.FEMALE)
    assert child.father_id == "husband"
    assert child.mother_id == "wife"
    assert child.legitimate
    assert child.status is CharacterStatus.CHILD
    assert not child.head_of_gens
    assert child.alive
    pool = registry.name_pool(GENS_A)
    expected_names = {
        pool.key_for(sex.value, index)
        for sex in Sex
        for index in range(len(pool.male if sex is Sex.MALE else pool.female))
    }
    assert child.name_key in expected_names
    assert registry.localization[child.name_key]  # type: ignore[index]
    assert len(child.traits) <= rules.trait_count_max
    assert set(child.traits) <= set(registry.trait_ids())

    assert state.dynasty.sequences == {"marriage": 1, "char": 1}
    assert len(state.chronicle.entries) == 1
    entry = state.chronicle.entries[0]
    assert entry.tick == 24
    assert entry.event_type == "birth"
    assert entry.summary_key == "chronicle.birth"
    assert entry.data == {
        "character_id": child_id,
        "gens_id": GENS_A,
        "mother_id": "wife",
        "father_id": "husband",
    }
    assert state.rng_streams == ()
    assert rng.snapshot() == []


def test_birth_roll_uses_derived_streams_without_consuming_other_rng(
    registry: ContentRegistry,
) -> None:
    state = _married_couple()
    rules = _rules(registry, birth_chance_per_10000=10_000, marriage_chance_per_10000=0)
    rng = RngService(42)
    rng.stream("lifecycle").randrange(10_000)
    before = rng.snapshot()

    _run(registry, state, tick=24, rules=rules, rng=rng)

    assert rng.snapshot() == before
    assert state.dynasty.sequences.get("char") == 1


def test_birth_chance_zero_prevents_births(registry: ContentRegistry) -> None:
    state = _married_couple()
    rules = _rules(registry, birth_chance_per_10000=0, marriage_chance_per_10000=0)

    _run(registry, state, tick=24, rules=rules)

    assert set(state.dynasty.characters) == {"husband", "wife"}
    assert state.dynasty.sequences == {"marriage": 1}
    assert state.chronicle.entries == ()


@pytest.mark.parametrize(("month", "half"), [(2, 0), (1, 1)])
def test_birth_requires_the_wifes_birthday(
    registry: ContentRegistry,
    month: int,
    half: int,
) -> None:
    state = _married_couple(wife_birth_month=month, wife_birth_half=half)
    rules = _rules(registry, birth_chance_per_10000=10_000, marriage_chance_per_10000=0)

    _run(registry, state, tick=24, rules=rules)

    assert set(state.dynasty.characters) == {"husband", "wife"}
    assert state.dynasty.sequences == {"marriage": 1}


@pytest.mark.parametrize(
    ("wife_birth_year", "expect_birth"),
    [(-312, False), (-313, True), (-339, True), (-340, False)],
)
def test_birth_respects_wife_age_bounds(
    registry: ContentRegistry,
    wife_birth_year: int,
    expect_birth: bool,
) -> None:
    state = _married_couple(wife_birth_year=wife_birth_year)
    rules = _rules(registry, birth_chance_per_10000=10_000, marriage_chance_per_10000=0)

    _run(registry, state, tick=24, rules=rules)

    assert ("char_1" in state.dynasty.characters) is expect_birth
    assert _birth_entry_count(state) == (1 if expect_birth else 0)


def test_birth_respects_max_children_per_marriage(registry: ContentRegistry) -> None:
    existing = _character(
        "child_existing",
        birth_year=-305,
        status=CharacterStatus.CHILD,
        father_id="husband",
        mother_id="wife",
    )
    state = _married_couple(children=(existing,))
    rules = _rules(
        registry,
        birth_chance_per_10000=10_000,
        marriage_chance_per_10000=0,
        max_children_per_marriage=1,
    )

    _run(registry, state, tick=24, rules=rules)

    assert "char_1" not in state.dynasty.characters
    assert _birth_entry_count(state) == 0


def test_birth_respects_minimum_spacing_between_children(registry: ContentRegistry) -> None:
    too_close = _character(
        "child_existing",
        birth_year=-300,
        status=CharacterStatus.CHILD,
        father_id="husband",
        mother_id="wife",
    )
    state = _married_couple(children=(too_close,))
    rules = _rules(registry, birth_chance_per_10000=10_000, marriage_chance_per_10000=0)

    _run(registry, state, tick=24, rules=rules)
    assert "char_1" not in state.dynasty.characters

    spaced = _character(
        "child_existing",
        birth_year=-301,
        status=CharacterStatus.CHILD,
        father_id="husband",
        mother_id="wife",
    )
    spaced_state = _married_couple(children=(spaced,))
    _run(registry, spaced_state, tick=24, rules=rules)
    assert "char_1" in spaced_state.dynasty.characters
    assert _birth_entry_count(spaced_state) == 1


@pytest.mark.parametrize("dead_spouse", ["husband", "wife"])
def test_birth_is_skipped_when_a_spouse_is_dead(
    registry: ContentRegistry,
    dead_spouse: str,
) -> None:
    state = _married_couple()
    state.dynasty.mark_dead(dead_spouse, 10)
    rules = _rules(registry, birth_chance_per_10000=10_000, marriage_chance_per_10000=0)

    _run(registry, state, tick=24, rules=rules)

    assert "char_1" not in state.dynasty.characters
    assert _birth_entry_count(state) == 0


def test_birth_is_skipped_for_a_widowed_marriage(registry: ContentRegistry) -> None:
    state = _married_couple()
    state.dynasty.end_marriage("marriage_1", 24)
    rules = _rules(registry, birth_chance_per_10000=10_000, marriage_chance_per_10000=0)

    _run(registry, state, tick=24, rules=rules)

    assert state.dynasty.marriage("marriage_1").status is MarriageStatus.WIDOWED
    assert "char_1" not in state.dynasty.characters
    assert _birth_entry_count(state) == 0


def test_births_are_rolled_for_every_gens_including_the_inactive_one(
    registry: ContentRegistry,
) -> None:
    state = _state(
        [
            _character(
                "husband_a",
                gens_id=GENS_A,
                birth_year=-350,
                status=CharacterStatus.SENATOR,
                head_of_gens=True,
            ),
            _character(
                "wife_a",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                birth_year=-320,
                status=CharacterStatus.DAUGHTER,
            ),
            _character(
                "husband_b",
                gens_id=GENS_B,
                birth_year=-350,
                status=CharacterStatus.SENATOR,
                head_of_gens=True,
            ),
            _character(
                "wife_b",
                gens_id=GENS_A,
                sex=Sex.FEMALE,
                birth_year=-320,
                status=CharacterStatus.DAUGHTER,
            ),
        ],
        active_id="husband_a",
        tick=24,
    )
    state.dynasty.add_marriage("husband_a", "wife_a", 0)
    state.dynasty.add_marriage("husband_b", "wife_b", 0)
    rules = _rules(registry, birth_chance_per_10000=10_000, marriage_chance_per_10000=0)

    _run(registry, state, tick=24, rules=rules)
    runs = [
        (entry.data["gens_id"], entry.data["father_id"], entry.data["character_id"])
        for entry in state.chronicle.entries
        if entry.event_type == "birth"
    ]

    assert runs == [
        (GENS_A, "husband_a", "char_1"),
        (GENS_B, "husband_b", "char_2"),
    ]
    first = state.dynasty.character("char_1")
    second = state.dynasty.character("char_2")
    assert first.gens_id == GENS_A
    assert second.gens_id == GENS_B
    assert first.father_id == "husband_a"
    assert second.father_id == "husband_b"
    assert first.name_key is not None and first.name_key.startswith(f"name.{GENS_A}.")
    assert second.name_key is not None and second.name_key.startswith(f"name.{GENS_B}.")


def test_marriage_chance_zero_prevents_marriages(registry: ContentRegistry) -> None:
    state = _state(
        [
            _character(
                "man_a",
                birth_year=-320,
                status=CharacterStatus.EQUESTRIAN,
                head_of_gens=True,
            )
        ],
        tick=24,
    )
    rules = _rules(registry, birth_chance_per_10000=0, marriage_chance_per_10000=0)

    _run(registry, state, tick=24, rules=rules)

    assert state.dynasty.marriages == {}
    assert state.dynasty.sequences == {}
    assert state.dynasty.character("man_a").spouse_id is None
    assert state.chronicle.entries == ()


@pytest.mark.parametrize(("month", "half"), [(2, 0), (1, 1)])
def test_marriage_requires_the_mans_birthday(
    registry: ContentRegistry,
    month: int,
    half: int,
) -> None:
    state = _state(
        [
            _character(
                "man_a",
                birth_year=-320,
                birth_month=month,
                birth_half=half,
                status=CharacterStatus.EQUESTRIAN,
                head_of_gens=True,
            )
        ],
        tick=24,
    )
    rules = _rules(registry, birth_chance_per_10000=0, marriage_chance_per_10000=10_000)

    _run(registry, state, tick=24, rules=rules)

    assert state.dynasty.marriages == {}
    assert state.dynasty.character("man_a").spouse_id is None


@pytest.mark.parametrize(("man_birth_year", "expect_marriage"), [(-316, False), (-317, True)])
def test_marriage_respects_male_marriage_age(
    registry: ContentRegistry,
    man_birth_year: int,
    expect_marriage: bool,
) -> None:
    state = _state(
        [
            _character(
                "man_a",
                birth_year=man_birth_year,
                status=CharacterStatus.EQUESTRIAN,
                head_of_gens=True,
            )
        ],
        tick=24,
    )
    rules = _rules(registry, birth_chance_per_10000=0, marriage_chance_per_10000=10_000)

    _run(registry, state, tick=24, rules=rules)

    assert ("marriage_1" in state.dynasty.marriages) is expect_marriage


def test_marriage_prefers_the_closest_internal_bride_by_gap_and_id(
    registry: ContentRegistry,
) -> None:
    state = _state(
        [
            _character(
                "man_b",
                birth_year=-320,
                status=CharacterStatus.EQUESTRIAN,
                head_of_gens=True,
            ),
            _character(
                "woman_same_gens",
                gens_id=GENS_A,
                sex=Sex.FEMALE,
                birth_year=-320,
                status=CharacterStatus.DAUGHTER,
            ),
            _character(
                "woman_a",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                birth_year=-321,
                status=CharacterStatus.DAUGHTER,
            ),
            _character(
                "woman_z",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                birth_year=-319,
                status=CharacterStatus.DAUGHTER,
            ),
            _character(
                "woman_too_young",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                birth_year=-312,
                status=CharacterStatus.DAUGHTER,
            ),
            _character(
                "woman_too_old",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                birth_year=-330,
                status=CharacterStatus.DAUGHTER,
            ),
            _character(
                "woman_dead",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                birth_year=-320,
                status=CharacterStatus.DAUGHTER,
                alive=False,
                death_tick=5,
            ),
            _character(
                "married_man",
                gens_id=GENS_B,
                birth_year=-340,
                status=CharacterStatus.EQUESTRIAN,
                spouse_id="woman_married",
                head_of_gens=True,
            ),
            _character(
                "woman_married",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                birth_year=-330,
                status=CharacterStatus.DAUGHTER,
                spouse_id="married_man",
            ),
        ],
        active_id="man_b",
        tick=24,
    )
    rules = _rules(registry, birth_chance_per_10000=0, marriage_chance_per_10000=10_000)

    _run(registry, state, tick=24, rules=rules)

    assert list(state.dynasty.marriages) == ["marriage_1"]
    marriage = state.dynasty.marriage("marriage_1")
    assert marriage.husband_id == "man_b"
    assert marriage.wife_id == "woman_a"
    assert marriage.status is MarriageStatus.ACTIVE
    assert state.dynasty.sequences == {"marriage": 1}
    assert "char_1" not in state.dynasty.characters
    wife = state.dynasty.character("woman_a")
    husband = state.dynasty.character("man_b")
    assert wife.gens_id == GENS_A
    assert wife.natal_gens_id == GENS_B
    assert wife.status is CharacterStatus.WIFE
    assert wife.spouse_id == "man_b"
    assert husband.spouse_id == "woman_a"
    assert state.dynasty.character("woman_same_gens").spouse_id is None
    assert state.dynasty.character("woman_married").spouse_id == "married_man"
    assert len(state.chronicle.entries) == 1
    entry = state.chronicle.entries[0]
    assert entry.event_type == "marriage"
    assert entry.summary_key == "chronicle.marriage"
    assert entry.data == {
        "marriage_id": "marriage_1",
        "gens_id": GENS_A,
        "husband_id": "man_b",
        "wife_id": "woman_a",
    }


@pytest.mark.parametrize(
    ("woman_age", "expect_internal"),
    [(14, True), (30, True), (13, False), (31, False)],
)
def test_internal_bride_respects_female_marriage_age_and_age_cap(
    registry: ContentRegistry,
    woman_age: int,
    expect_internal: bool,
) -> None:
    state = _state(
        [
            _character(
                "man_a",
                birth_year=-320,
                status=CharacterStatus.EQUESTRIAN,
                head_of_gens=True,
            ),
            _character(
                "woman_candidate",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                birth_year=-299 - woman_age,
                status=CharacterStatus.DAUGHTER,
            ),
        ],
        active_id="man_a",
        tick=24,
    )
    rules = _rules(registry, birth_chance_per_10000=0, marriage_chance_per_10000=10_000)

    _run(registry, state, tick=24, rules=rules)

    marriage = state.dynasty.marriage("marriage_1")
    if expect_internal:
        assert marriage.wife_id == "woman_candidate"
        assert "char_1" not in state.dynasty.characters
        assert state.dynasty.sequences == {"marriage": 1}
    else:
        assert marriage.wife_id == "char_1"
        assert state.dynasty.character("woman_candidate").spouse_id is None
        assert state.dynasty.character("char_1").natal_gens_id == GENS_B
        assert state.dynasty.sequences == {"marriage": 1, "char": 1}


@pytest.mark.parametrize(
    ("woman_age", "expect_internal"),
    [(15, True), (14, False)],
)
def test_internal_bride_respects_max_spouse_age_gap(
    registry: ContentRegistry,
    woman_age: int,
    expect_internal: bool,
) -> None:
    state = _state(
        [
            _character(
                "man_a",
                birth_year=-329,
                status=CharacterStatus.EQUESTRIAN,
                head_of_gens=True,
            ),
            _character(
                "woman_candidate",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                birth_year=-299 - woman_age,
                status=CharacterStatus.DAUGHTER,
            ),
        ],
        active_id="man_a",
        tick=24,
    )
    rules = _rules(
        registry,
        birth_chance_per_10000=0,
        marriage_chance_per_10000=10_000,
        max_spouse_age_gap=15,
    )

    _run(registry, state, tick=24, rules=rules)

    marriage = state.dynasty.marriage("marriage_1")
    if expect_internal:
        assert marriage.wife_id == "woman_candidate"
    else:
        assert marriage.wife_id == "char_1"
        assert state.dynasty.character("char_1").natal_gens_id == GENS_B


def test_external_bride_is_created_from_another_gens_with_a_localized_name(
    registry: ContentRegistry,
) -> None:
    state = _state(
        [
            _character(
                "man_a",
                birth_year=-320,
                status=CharacterStatus.EQUESTRIAN,
                head_of_gens=True,
            )
        ],
        tick=24,
    )
    rules = _rules(registry, birth_chance_per_10000=0, marriage_chance_per_10000=10_000)
    rng = RngService(42)

    _run(registry, state, tick=24, rules=rules, rng=rng)

    probe = RngService(42).derived(DEMOGRAPHY_STREAM, "marriage:man_a:-299")
    assert probe.randrange(10_000) < 10_000
    assert probe.randrange(1) == 0
    expected_age = 14 + probe.randrange(30 - 14 + 1)

    assert set(state.dynasty.characters) == {"man_a", "char_1"}
    bride = state.dynasty.character("char_1")
    assert bride.sex is Sex.FEMALE
    assert bride.birth == BirthDate.from_age(-299, expected_age)
    assert bride.gens_id == GENS_A
    assert bride.natal_gens_id == GENS_B
    assert bride.status is CharacterStatus.WIFE
    assert bride.spouse_id == "man_a"
    assert state.dynasty.character("man_a").spouse_id == "char_1"
    pool = registry.name_pool(GENS_B)
    expected_names = {pool.key_for("female", index) for index in range(len(pool.female))}
    assert bride.name_key in expected_names
    assert bride.name_key in registry.localization
    assert len(bride.traits) <= rules.trait_count_max
    assert set(bride.traits) <= set(registry.trait_ids())
    assert state.dynasty.sequences == {"char": 1, "marriage": 1}
    assert [entry.event_type for entry in state.chronicle.entries] == ["marriage"]
    assert state.chronicle.entries[0].data["wife_id"] == "char_1"
    assert rng.snapshot() == []


def test_external_bride_requires_another_existing_gens(registry: ContentRegistry) -> None:
    state = _state(
        [
            _character(
                "man_a",
                birth_year=-320,
                status=CharacterStatus.EQUESTRIAN,
                head_of_gens=True,
            )
        ],
        gens_ids=(GENS_A,),
        tick=24,
    )
    rules = _rules(registry, birth_chance_per_10000=0, marriage_chance_per_10000=10_000)

    _run(registry, state, tick=24, rules=rules)

    assert state.dynasty.marriages == {}
    assert state.dynasty.sequences == {}
    assert set(state.dynasty.characters) == {"man_a"}


def test_external_bride_returns_nothing_when_no_age_fits(registry: ContentRegistry) -> None:
    state = _state(
        [
            _character(
                "old_man",
                birth_year=-349,
                status=CharacterStatus.EQUESTRIAN,
                head_of_gens=True,
            )
        ],
        tick=24,
    )
    rules = _rules(
        registry,
        birth_chance_per_10000=0,
        marriage_chance_per_10000=10_000,
        max_spouse_age_gap=15,
        external_bride_max_age=30,
    )

    _run(registry, state, tick=24, rules=rules)

    assert state.dynasty.marriages == {}
    assert state.dynasty.sequences == {}
    assert set(state.dynasty.characters) == {"old_man"}
    assert state.chronicle.entries == ()


def test_marriage_stops_when_gens_reaches_the_active_marriage_limit(
    registry: ContentRegistry,
) -> None:
    state = _state(
        [
            _character(
                "candidate",
                birth_year=-320,
                status=CharacterStatus.EQUESTRIAN,
                head_of_gens=True,
            ),
            _character("existing_husband", birth_year=-330, status=CharacterStatus.SENATOR),
            _character(
                "existing_wife",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                birth_year=-325,
                status=CharacterStatus.DAUGHTER,
            ),
        ],
        active_id="candidate",
        tick=24,
    )
    state.dynasty.add_marriage("existing_husband", "existing_wife", 0)
    rules = _rules(
        registry,
        birth_chance_per_10000=0,
        marriage_chance_per_10000=10_000,
        max_active_marriages_per_gens=1,
    )

    _run(registry, state, tick=24, rules=rules)

    assert list(state.dynasty.marriages) == ["marriage_1"]
    assert state.dynasty.character("candidate").spouse_id is None
    assert state.dynasty.sequences == {"marriage": 1}
    assert state.chronicle.entries == ()


def test_marriage_stops_after_the_first_candidate_in_a_gens(
    registry: ContentRegistry,
) -> None:
    state = _state(
        [
            _character(
                "cand_a",
                birth_year=-320,
                status=CharacterStatus.EQUESTRIAN,
            ),
            _character(
                "cand_b",
                birth_year=-321,
                status=CharacterStatus.EQUESTRIAN,
            ),
        ],
        tick=24,
    )
    rules = _rules(
        registry,
        birth_chance_per_10000=0,
        marriage_chance_per_10000=10_000,
        max_active_marriages_per_gens=1,
    )

    _run(registry, state, tick=24, rules=rules)

    assert list(state.dynasty.marriages) == ["marriage_1"]
    marriage = state.dynasty.marriage("marriage_1")
    assert marriage.husband_id == "cand_a"
    assert state.dynasty.character("cand_a").spouse_id is not None
    assert state.dynasty.character("cand_b").spouse_id is None
    assert [entry.event_type for entry in state.chronicle.entries] == ["marriage"]


@pytest.mark.parametrize(
    "extra_character",
    [
        {"legitimate": False},
        {"alive": False, "death_tick": 5},
    ],
)
def test_ineligible_men_are_not_marriage_candidates(
    registry: ContentRegistry,
    extra_character: dict[str, object],
) -> None:
    state = _state(
        [
            _character(
                "man_a",
                birth_year=-320,
                status=CharacterStatus.EQUESTRIAN,
                **extra_character,  # type: ignore[arg-type]
            )
        ],
        tick=24,
    )
    rules = _rules(registry, birth_chance_per_10000=0, marriage_chance_per_10000=10_000)

    _run(registry, state, tick=24, rules=rules)

    assert state.dynasty.marriages == {}
    assert state.dynasty.character("man_a").spouse_id is None


def test_married_man_with_spouse_link_is_not_a_marriage_candidate(
    registry: ContentRegistry,
) -> None:
    state = _state(
        [
            _character(
                "man_a",
                birth_year=-320,
                status=CharacterStatus.SENATOR,
                spouse_id="wife_x",
            ),
            _character(
                "wife_x",
                sex=Sex.FEMALE,
                birth_year=-325,
                status=CharacterStatus.WIFE,
                spouse_id="man_a",
            ),
        ],
        active_id="man_a",
        tick=24,
    )
    rules = _rules(registry, birth_chance_per_10000=0, marriage_chance_per_10000=10_000)

    _run(registry, state, tick=24, rules=rules)

    assert state.dynasty.marriages == {}
    assert state.dynasty.character("man_a").spouse_id == "wife_x"
    assert state.dynasty.character("wife_x").spouse_id == "man_a"
    assert state.chronicle.entries == ()


def test_demography_is_deterministic_and_independent_of_mapping_order(
    registry: ContentRegistry,
) -> None:
    def build(reverse: bool) -> CampaignState:
        characters = [
            _character(
                "husband_a",
                birth_year=-350,
                status=CharacterStatus.SENATOR,
                head_of_gens=True,
            ),
            _character(
                "wife_a",
                gens_id=GENS_B,
                sex=Sex.FEMALE,
                birth_year=-320,
                status=CharacterStatus.DAUGHTER,
            ),
            _character(
                "husband_b",
                gens_id=GENS_B,
                birth_year=-350,
                status=CharacterStatus.SENATOR,
                head_of_gens=True,
            ),
            _character(
                "wife_b",
                gens_id=GENS_A,
                sex=Sex.FEMALE,
                birth_year=-320,
                status=CharacterStatus.DAUGHTER,
            ),
            _character(
                "single",
                birth_year=-320,
                status=CharacterStatus.EQUESTRIAN,
            ),
        ]
        if reverse:
            characters.reverse()
        state = _state(
            characters,
            gens_ids=(GENS_B, GENS_A) if reverse else (GENS_A, GENS_B),
            active_id="husband_a",
            tick=24,
        )
        state.dynasty.add_marriage("husband_a", "wife_a", 0)
        state.dynasty.add_marriage("husband_b", "wife_b", 0)
        return state

    rules = _rules(registry, birth_chance_per_10000=10_000, marriage_chance_per_10000=10_000)
    forward = build(reverse=False)
    reversed_state = build(reverse=True)

    _run(registry, forward, tick=24, rules=rules)
    _run(registry, reversed_state, tick=24, rules=rules)

    assert forward == reversed_state
    assert state_hash(forward) == state_hash(reversed_state)
    assert forward.rng_streams == ()
    assert len(forward.dynasty.marriages) == 3
    assert _birth_entry_count(forward) == 2


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"male_marriage_age": -1}, "must be non-negative"),
        ({"max_active_marriages_per_gens": 0}, "must be positive"),
        ({"max_children_per_marriage": 0}, "must be positive"),
        ({"female_marriage_age": 20, "max_fertility_age": 19}, "must not be below"),
        ({"marriage_chance_per_10000": 10_001}, "must not exceed 10000"),
        ({"birth_chance_per_10000": 10_001}, "must not exceed 10000"),
        ({"male_birth_per_10000": 10_001}, "must not exceed 10000"),
        (
            {"external_bride_min_age": 31, "external_bride_max_age": 30},
            "exceeds external_bride_max_age",
        ),
        ({"external_bride_min_age": 13}, "must not be below female_marriage_age"),
    ],
)
def test_demography_rules_validate_bounds(
    registry: ContentRegistry,
    changes: dict[str, object],
    message: str,
) -> None:
    base = registry.dynasty_rules.demography
    with pytest.raises(ValueError, match=message):
        replace(base, **changes)  # type: ignore[arg-type]


def test_demography_rules_reject_non_integer_values(registry: ContentRegistry) -> None:
    base = registry.dynasty_rules.demography
    with pytest.raises(TypeError):
        replace(base, male_marriage_age=True)
    with pytest.raises(TypeError):
        replace(base, birth_chance_per_10000="2200")  # type: ignore[arg-type]
