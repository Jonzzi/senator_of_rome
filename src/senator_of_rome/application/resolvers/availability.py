"""Availability rules for content-defined actions."""

from __future__ import annotations

from senator_of_rome.application.ports.content import ActionDefinition
from senator_of_rome.domain.campaign.state import CampaignState


def action_available(state: CampaignState, definition: ActionDefinition) -> bool:
    """Return whether the player can perform ``definition`` right now."""
    if state.endgame.is_finished:
        return False
    if state.turn.phase is not definition.phase:
        return False
    return definition.cost_ap <= state.turn.ap_remaining
