"""Create a new campaign from static content and a seed."""

from __future__ import annotations

from senator_of_rome.application.ports.content import (
    ContentPort,
    DynastyDefinition,
    ScenarioStart,
)
from senator_of_rome.application.resolvers.information import deliver_due, schedule_message
from senator_of_rome.core.ids import ScenarioId, derive_campaign_id
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.campaign.meta import CampaignMeta
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.dynasty.character import Character
from senator_of_rome.domain.dynasty.gens import Gens
from senator_of_rome.domain.dynasty.state import DynastyState
from senator_of_rome.domain.endgame.chronicle import ChronicleState
from senator_of_rome.domain.endgame.state import EndgameState
from senator_of_rome.domain.information.state import InformationState, KnowledgeState
from senator_of_rome.domain.obligations.state import ObligationsState
from senator_of_rome.domain.time.turn import Phase, TurnState
from senator_of_rome.domain.world.state import WorldState


def _select_dynasty(
    definitions: tuple[DynastyDefinition, ...],
    dynasty_id: str | None,
    character_id: str | None,
) -> tuple[DynastyDefinition, Character]:
    if not definitions:
        raise ValueError("content defines no playable dynasties")
    if dynasty_id is None:
        definition = definitions[0]
    else:
        matches = [item for item in definitions if item.id == dynasty_id]
        if not matches:
            raise ValueError(f"unknown dynasty: {dynasty_id!r}")
        definition = matches[0]

    if character_id is None:
        character = definition.start_character()
    else:
        candidates = [item for item in definition.characters if item.id == character_id]
        if not candidates:
            raise ValueError(f"character {character_id!r} is not in dynasty {definition.id!r}")
        character = candidates[0]
    if not character.alive:
        raise ValueError(f"character {character.id!r} is not alive")
    return definition, character


def _starting_marriages(dynasty: DynastyState, start_tick: Tick) -> None:
    """Create active marriage records from mutual spouse links in content."""
    seen: set[str] = set()
    for character_id in sorted(dynasty.characters):
        character = dynasty.characters[character_id]
        spouse_id = character.spouse_id
        if spouse_id is None or character.id in seen:
            continue
        spouse = dynasty.characters.get(spouse_id)
        if spouse is None:
            raise ValueError(f"character {character.id!r} references unknown spouse {spouse_id!r}")
        if spouse.spouse_id != character.id:
            raise ValueError(
                f"spouse link between {character.id!r} and {spouse_id!r} is not mutual"
            )
        if character.is_male and not spouse.is_male:
            husband, wife = character, spouse
        elif spouse.is_male and not character.is_male:
            husband, wife = spouse, character
        else:
            raise ValueError(f"spouses {character.id!r} and {spouse_id!r} must be opposite sex")
        seen.add(husband.id)
        seen.add(wife.id)
        dynasty.add_marriage(husband.id, wife.id, start_tick)


def _schedule_start_messages(
    state: CampaignState,
    content: ContentPort,
    scenario: ScenarioStart,
    actor_id: str,
) -> None:
    """Schedule every message the scenario starts with.

    Delivery is a separate step so the initial queue follows the same
    priority and capacity rules as every later turn.
    """
    for item in scenario.messages:
        try:
            definition = content.message_definition(item.message_id)
        except KeyError as exc:
            raise ValueError(f"scenario start message {item.message_id!r} is not defined") from exc
        schedule_message(
            state,
            definition,
            recipient=actor_id,
            delay_ticks=item.delay_ticks,
        )


def create_campaign(
    content: ContentPort,
    *,
    campaign_seed: int,
    dynasty_id: str | None = None,
    character_id: str | None = None,
) -> CampaignState:
    """Build the initial state for a new campaign.

    The campaign is deterministic: the id is derived from the seed, scenario,
    content version and starting character, and all starting values come from
    content.
    """
    scenario = content.scenario_start()
    calendar = content.calendar_info.calendar
    start_tick = calendar.require_tick(scenario.start_tick)
    rules = content.turn_rules
    dynasty_rules = content.dynasty_rules
    definitions = content.dynasty_definitions()
    definition, character = _select_dynasty(definitions, dynasty_id, character_id)
    start_year = calendar.to_date(start_tick).historical_year
    age = character.age_at(start_year)
    stage = dynasty_rules.life_stage.stage_for_age(age)
    action_points = rules.ap_for(stage)
    remaining_ticks = calendar.total_ticks - start_tick
    turn_span = min(rules.span_for(stage), remaining_ticks)

    meta = CampaignMeta(
        campaign_id=derive_campaign_id(
            campaign_seed,
            scenario.id,
            content.content_version,
            variant=f"{definition.id}:{character.id}",
        ),
        campaign_seed=campaign_seed,
        scenario_id=ScenarioId(scenario.id),
        content_version=content.content_version,
        schema_version=content.schema_version,
        created_tick=start_tick,
    )

    world = WorldState(
        controllers=dict(scenario.controllers),
        contested=scenario.contested,
    )

    # TODO(info): replace the scenario snapshot with discovered knowledge once
    # the information layer exists. At the start the map and its rulers are
    # common knowledge, so the player knows every province and its controller.
    knowledge = KnowledgeState(
        actor_id=character.id,
        known_provinces=tuple(sorted(world.controllers)),
        perceived_owners=dict(world.controllers),
        contested=world.contested,
    )
    gens: dict[str, Gens] = {}
    for item in definitions:
        gens[str(item.gens.id)] = item.gens
    characters: dict[str, Character] = {}
    for item in definitions:
        for member in item.characters:
            if member.id in characters:
                raise ValueError(f"duplicate character id across dynasties: {member.id!r}")
            characters[member.id] = member
    dynasty = DynastyState(
        active_character_id=character.id,
        gens=gens,
        characters=characters,
    )
    _starting_marriages(dynasty, start_tick)

    state = CampaignState(
        meta=meta,
        tick=Tick(start_tick),
        turn=TurnState(
            index=0,
            phase=Phase.LETTERS,
            ap_total=action_points,
            ap_remaining=action_points,
            span_ticks=turn_span,
        ),
        rng_streams=(),
        world=world,
        dynasty=dynasty,
        information=InformationState(knowledge={character.id: knowledge}),
        obligations=ObligationsState(),
        chronicle=ChronicleState(),
        endgame=EndgameState(),
    )
    _schedule_start_messages(state, content, scenario, character.id)
    deliver_due(
        state,
        actor_id=character.id,
        tick=Tick(start_tick),
        rules=content.information_rules,
    )
    return state
