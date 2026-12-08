"""Create a new campaign from static content and a seed."""

from __future__ import annotations

from senator_of_rome.application.ports.content import ContentPort
from senator_of_rome.core.ids import ScenarioId, derive_campaign_id
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.campaign.meta import CampaignMeta
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.dynasty.state import DynastyState, PlayerState
from senator_of_rome.domain.endgame.chronicle import ChronicleState
from senator_of_rome.domain.endgame.state import EndgameState
from senator_of_rome.domain.information.state import InformationState, KnowledgeState
from senator_of_rome.domain.obligations.state import ObligationsState
from senator_of_rome.domain.time.turn import Phase, TurnState
from senator_of_rome.domain.world.state import WorldState


def create_campaign(content: ContentPort, *, campaign_seed: int) -> CampaignState:
    """Build the initial state for a new campaign.

    The campaign is deterministic: the id is derived from the seed, scenario and
    content version, and all starting values come from content.
    """
    scenario = content.scenario_start()
    calendar = content.calendar_info.calendar
    start_tick = calendar.require_tick(scenario.start_tick)
    rules = content.turn_rules
    stage = rules.default_life_stage
    action_points = rules.ap_for(stage)
    remaining_ticks = calendar.total_ticks - start_tick
    turn_span = min(rules.span_for(stage), remaining_ticks)

    meta = CampaignMeta(
        campaign_id=derive_campaign_id(
            campaign_seed,
            scenario.id,
            content.content_version,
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
    player = PlayerState(life_stage=stage)
    knowledge = KnowledgeState(
        actor_id=player.actor_id,
        known_provinces=tuple(sorted(world.controllers)),
        perceived_owners=dict(world.controllers),
        contested=world.contested,
    )

    return CampaignState(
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
        dynasty=DynastyState(player=player),
        information=InformationState(knowledge={player.actor_id: knowledge}),
        obligations=ObligationsState(),
        chronicle=ChronicleState(),
        endgame=EndgameState(),
    )
