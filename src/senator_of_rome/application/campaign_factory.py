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
from senator_of_rome.domain.dynasty.state import DynastyState
from senator_of_rome.domain.endgame.chronicle import ChronicleState
from senator_of_rome.domain.endgame.state import EndgameState
from senator_of_rome.domain.information.state import InformationState, KnowledgeState
from senator_of_rome.domain.obligations.state import ObligationsState
from senator_of_rome.domain.time.turn import Phase, TurnState
from senator_of_rome.domain.world.state import WorldState


def _select_dynasty(
    content: ContentPort,
    dynasty_id: str | None,
    character_id: str | None,
) -> tuple[DynastyDefinition, Character]:
    definitions = content.dynasty_definitions()
    if not definitions:
        raise ValueError("content defines no playable dynasties")
    definition = definitions[0] if dynasty_id is None else content.dynasty_definition(dynasty_id)

    if character_id is None:
        character = definition.start_character()
    else:
        matches = [item for item in definition.characters if item.id == character_id]
        if not matches:
            raise ValueError(f"character {character_id!r} is not in dynasty {definition.id!r}")
        character = matches[0]
    if not character.alive:
        raise ValueError(f"character {character.id!r} is not alive")
    return definition, character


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
    definition, character = _select_dynasty(content, dynasty_id, character_id)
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
    dynasty = DynastyState(
        active_character_id=character.id,
        gens={definition.gens.id: definition.gens},
        characters={member.id: member for member in definition.characters},
    )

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
