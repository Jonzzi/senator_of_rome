"""Deterministic procedural demography: aging, births and marriages."""

from __future__ import annotations

from dataclasses import replace
from random import Random

from senator_of_rome.application.ports.content import ContentPort, NamePool
from senator_of_rome.core.ids import CharacterId, GensId
from senator_of_rome.core.rng import RngService
from senator_of_rome.core.time import CampaignCalendar, Tick
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.dynasty.birth import BirthDate
from senator_of_rome.domain.dynasty.character import (
    Attributes,
    Character,
    CharacterStatus,
    Personality,
    Sex,
)
from senator_of_rome.domain.dynasty.life_stage import LifeStagePolicy
from senator_of_rome.domain.dynasty.mortality import is_birthday
from senator_of_rome.domain.dynasty.rules import DemographyRules
from senator_of_rome.domain.dynasty.state import DynastyState
from senator_of_rome.domain.endgame.chronicle import ChronicleEntry

DEMOGRAPHY_STREAM = "demography"
_ROLL_SCALE = 10_000


def run_demography(
    state: CampaignState,
    *,
    tick: Tick,
    calendar: CampaignCalendar,
    rng: RngService,
    content: ContentPort,
    rules: DemographyRules,
    life_stage: LifeStagePolicy,
) -> None:
    """Advance annual aging, births and marriages for every gens.

    Every living gens is simulated, not only the active one. Events are written
    to the chronicle with their ``gens_id`` so the player-facing view can filter
    them to the active gens. The campaign's initial tick is an authored
    snapshot, so annual marriage and birth rolls start after it.

    Every roll uses a stateless derived stream with its entity and year in the
    context. That keeps results reproducible without saving a growing random
    state for every character or marriage ever created.
    """
    dynasty = state.dynasty
    calendar_date = calendar.to_date(tick)
    year = calendar_date.historical_year

    _age_children(dynasty, year=year, childhood_max_age=life_stage.childhood_max_age)
    if tick > state.meta.created_tick:
        _roll_births(
            state,
            dynasty=dynasty,
            tick=tick,
            year=year,
            calendar=calendar,
            rng=rng,
            content=content,
            rules=rules,
        )
        _arrange_marriages(
            state,
            dynasty=dynasty,
            tick=tick,
            year=year,
            calendar=calendar,
            rng=rng,
            content=content,
            rules=rules,
        )
    for gens_id in sorted(dynasty.gens):
        dynasty.ensure_head_of_gens(gens_id)


def _age_children(dynasty: DynastyState, *, year: int, childhood_max_age: int) -> None:
    """Turn children into adult equestrians or daughters once they outgrow childhood."""
    for character_id in sorted(dynasty.characters):
        character = dynasty.characters[character_id]
        if not character.alive or character.status is not CharacterStatus.CHILD:
            continue
        age = character.age_at(year)
        if age <= childhood_max_age:
            continue
        adult_status = CharacterStatus.EQUESTRIAN if character.is_male else CharacterStatus.DAUGHTER
        dynasty.replace_character(replace(character, status=adult_status))


def _roll_births(
    state: CampaignState,
    *,
    dynasty: DynastyState,
    tick: Tick,
    year: int,
    calendar: CampaignCalendar,
    rng: RngService,
    content: ContentPort,
    rules: DemographyRules,
) -> None:
    """Roll annual births for every active marriage."""
    date = calendar.to_date(tick)
    for marriage in sorted(dynasty.marriages.values(), key=lambda item: item.id):
        if not marriage.is_active:
            continue
        husband = dynasty.character(marriage.husband_id)
        wife = dynasty.character(marriage.wife_id)
        if not husband.alive or not wife.alive:
            continue
        if not is_birthday(wife, tick, calendar):
            continue
        wife_age = wife.age_at(year)
        if not rules.female_marriage_age <= wife_age <= rules.max_fertility_age:
            continue
        children = dynasty.children_of_marriage(marriage)
        if len(children) >= rules.max_children_per_marriage:
            continue
        if children:
            last_child = children[-1]
            if last_child.birth.age_at(year) < rules.min_birth_spacing_years:
                continue
        stream = rng.derived(DEMOGRAPHY_STREAM, f"birth:{marriage.id}:{year}")
        if stream.randrange(_ROLL_SCALE) >= rules.birth_chance_per_10000:
            continue

        child_id = CharacterId(dynasty.next_id("char"))
        birth = BirthDate(year=date.historical_year, month=date.month, half=date.half)
        child = _create_character(
            content=content,
            rng=rng,
            character_id=child_id,
            gens_id=husband.gens_id,
            birth=birth,
            pool=content.name_pool(husband.gens_id),
            rules=rules,
            father_id=husband.id,
            mother_id=wife.id,
            status=CharacterStatus.CHILD,
        )
        dynasty.add_character(child)
        state.chronicle.add(
            ChronicleEntry(
                tick=tick,
                event_type="birth",
                summary_key="chronicle.birth",
                data={
                    "character_id": child.id,
                    "gens_id": husband.gens_id,
                    "mother_id": wife.id,
                    "father_id": husband.id,
                },
            )
        )


def _arrange_marriages(
    state: CampaignState,
    *,
    dynasty: DynastyState,
    tick: Tick,
    year: int,
    calendar: CampaignCalendar,
    rng: RngService,
    content: ContentPort,
    rules: DemographyRules,
) -> None:
    """Roll annual marriage chances for unmarried men of every gens."""
    for gens_id in sorted(dynasty.gens):
        if len(dynasty.active_marriages_of_gens(gens_id)) >= rules.max_active_marriages_per_gens:
            continue
        candidates = sorted(
            (
                character
                for character in dynasty.members_of(gens_id)
                if character.alive
                and character.is_male
                and character.legitimate
                and character.spouse_id is None
                and dynasty.active_marriage_of(character.id) is None
                and character.age_at(year) >= rules.male_marriage_age
            ),
            key=lambda character: character.id,
        )
        for candidate in candidates:
            if (
                len(dynasty.active_marriages_of_gens(gens_id))
                >= rules.max_active_marriages_per_gens
            ):
                break
            man = dynasty.character(candidate.id)
            if not man.alive or man.spouse_id is not None:
                continue
            if dynasty.active_marriage_of(man.id) is not None:
                continue
            if not is_birthday(man, tick, calendar):
                continue
            stream = rng.derived(DEMOGRAPHY_STREAM, f"marriage:{man.id}:{year}")
            if stream.randrange(_ROLL_SCALE) >= rules.marriage_chance_per_10000:
                continue

            man_age = man.age_at(year)
            bride = _choose_internal_bride(
                dynasty,
                man=man,
                man_age=man_age,
                year=year,
                rules=rules,
            )
            if bride is None:
                bride = _create_external_bride(
                    dynasty,
                    content=content,
                    rng=rng,
                    stream=stream,
                    man=man,
                    man_age=man_age,
                    year=year,
                    rules=rules,
                )
                if bride is None:
                    continue
                dynasty.add_character(bride)
            marriage = dynasty.add_marriage(man.id, bride.id, tick)
            state.chronicle.add(
                ChronicleEntry(
                    tick=tick,
                    event_type="marriage",
                    summary_key="chronicle.marriage",
                    data={
                        "marriage_id": marriage.id,
                        "gens_id": man.gens_id,
                        "husband_id": man.id,
                        "wife_id": bride.id,
                    },
                )
            )


def _choose_internal_bride(
    dynasty: DynastyState,
    *,
    man: Character,
    man_age: int,
    year: int,
    rules: DemographyRules,
) -> Character | None:
    """Pick an unmarried woman of another gens, closest in age first."""
    candidates: list[tuple[int, str, Character]] = []
    for character_id in sorted(dynasty.characters):
        woman = dynasty.characters[character_id]
        if not woman.alive or woman.is_male:
            continue
        if woman.gens_id == man.gens_id:
            continue
        if woman.spouse_id is not None or dynasty.active_marriage_of(woman.id) is not None:
            continue
        age = woman.age_at(year)
        if not rules.female_marriage_age <= age <= rules.external_bride_max_age:
            continue
        gap = abs(man_age - age)
        if gap > rules.max_spouse_age_gap:
            continue
        candidates.append((gap, woman.id, woman))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[0][2]


def _create_external_bride(
    dynasty: DynastyState,
    *,
    content: ContentPort,
    rng: RngService,
    stream: Random,
    man: Character,
    man_age: int,
    year: int,
    rules: DemographyRules,
) -> Character | None:
    """Create a bride from another existing gens when no internal bride is available."""
    other_gens = sorted(gens_id for gens_id in dynasty.gens if gens_id != man.gens_id)
    if not other_gens:
        return None
    birth_gens_key = other_gens[stream.randrange(len(other_gens))]
    lower_age = max(rules.external_bride_min_age, man_age - rules.max_spouse_age_gap)
    upper_age = min(rules.external_bride_max_age, man_age + rules.max_spouse_age_gap)
    if lower_age > upper_age:
        return None
    age = lower_age + stream.randrange(upper_age - lower_age + 1)
    birth = BirthDate.from_age(year, age)
    character_id = CharacterId(dynasty.next_id("char"))
    return _create_character(
        content=content,
        rng=rng,
        character_id=character_id,
        gens_id=GensId(birth_gens_key),
        birth=birth,
        pool=content.name_pool(birth_gens_key),
        rules=rules,
        sex=Sex.FEMALE,
        status=CharacterStatus.DAUGHTER,
    )


def _create_character(
    *,
    content: ContentPort,
    rng: RngService,
    character_id: CharacterId,
    gens_id: GensId,
    birth: BirthDate,
    pool: NamePool,
    rules: DemographyRules,
    sex: Sex | None = None,
    father_id: str | None = None,
    mother_id: str | None = None,
    status: CharacterStatus = CharacterStatus.CHILD,
) -> Character:
    """Create one procedurally generated character from a derived RNG stream."""
    stream = rng.derived(DEMOGRAPHY_STREAM, f"character:{character_id}")
    if sex is None:
        sex = Sex.MALE if stream.randrange(_ROLL_SCALE) < rules.male_birth_per_10000 else Sex.FEMALE
    entries = pool.male if sex is Sex.MALE else pool.female
    name_index = stream.randrange(len(entries))
    traits = _pick_traits(stream, content.trait_ids(), rules.trait_count_max)
    personality = Personality(
        ambition=stream.randrange(101),
        loyalty=stream.randrange(101),
        bond=stream.randrange(101),
    )
    attributes = Attributes(
        virtus=stream.randrange(1, 6),
        prudentia=stream.randrange(1, 6),
        gratia=stream.randrange(1, 6),
        astutia=stream.randrange(1, 6),
        fama=stream.randrange(101),
        pietas=stream.randrange(101),
    )
    return Character(
        id=character_id,
        gens_id=gens_id,
        birth=birth,
        sex=sex,
        father_id=None if father_id is None else CharacterId(father_id),
        mother_id=None if mother_id is None else CharacterId(mother_id),
        legitimate=True,
        traits=traits,
        personality=personality,
        attributes=attributes,
        status=status,
        head_of_gens=False,
        alive=True,
        name_key=pool.key_for(sex.value, name_index),
    )


def _pick_traits(stream: Random, trait_ids: tuple[str, ...], limit: int) -> tuple[str, ...]:
    if limit <= 0 or not trait_ids:
        return ()
    available = sorted(trait_ids)
    count = min(limit, len(available), stream.randrange(limit + 1))
    chosen: list[str] = []
    for _ in range(count):
        index = stream.randrange(len(available))
        chosen.append(available.pop(index))
    return tuple(chosen)
