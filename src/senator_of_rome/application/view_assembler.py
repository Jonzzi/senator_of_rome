"""Assemble :class:`PlayerView` from campaign state and the active actor's knowledge."""

from __future__ import annotations

from senator_of_rome.application.ports.content import ContentPort
from senator_of_rome.application.views.player_view import CampaignDateView, PlayerView
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.time.turn import Phase


def assemble_player_view(state: CampaignState, content: ContentPort) -> PlayerView:
    """Build the only view model the presentation layer may consume."""
    calendar_info = content.calendar_info
    date = calendar_info.calendar.to_date(state.tick)

    month_id = calendar_info.month_ids[date.month - 1]
    month_name = content.text(f"calendar.month.{month_id}.name")
    era_name = content.text("calendar.era.bc" if date.is_bc else "calendar.era.ad")
    half_name = content.text("calendar.half.first" if date.half == 0 else "calendar.half.second")
    date_label = content.text("calendar.format.date").format(
        month=month_name,
        half=half_name,
        year=date.display_year,
        era=era_name,
    )

    player = state.dynasty.player
    knowledge = state.information.for_actor(player.actor_id)
    map_view = content.build_map_view(
        known_provinces=knowledge.known_provinces,
        owners=knowledge.perceived_owners,
        contested=knowledge.contested,
    )

    return PlayerView(
        campaign_id=state.meta.campaign_id,
        # TODO(dynasty): use the active character's name once characters exist.
        player_name=content.text("ui.player.default_name"),
        life_stage_name=content.text(f"life_stage.{player.life_stage.value}.name"),
        date=CampaignDateView(
            year=date.display_year,
            era=era_name,
            month=month_name,
            half=half_name,
            label=date_label,
        ),
        turn_index=state.turn.index,
        phase=state.turn.phase,
        phase_name=content.text(f"phase.{state.turn.phase.value}.name"),
        ap_remaining=state.turn.ap_remaining,
        ap_total=state.turn.ap_total,
        turn_label=content.text("ui.topbar.turn"),
        ap_label=content.text("ui.topbar.ap"),
        campaign_finished=state.endgame.is_finished,
        can_advance_phase=not state.endgame.is_finished and state.turn.phase is not Phase.PERSONAL,
        can_end_turn=not state.endgame.is_finished,
        map=map_view,
    )
