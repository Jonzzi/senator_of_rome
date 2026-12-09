"""Presentation-safe player view models.

The UI receives only these immutable DTOs. They are assembled from the active
actor's knowledge and localization, never from ``WorldState`` directly.
"""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.application.views.map_view import MapView
from senator_of_rome.domain.time.turn import Phase


@dataclass(frozen=True, slots=True)
class CampaignDateView:
    """Localized campaign date with structured parts for the UI."""

    year: int
    era: str
    month: str
    half: str
    label: str


@dataclass(frozen=True, slots=True)
class PlayerView:
    """Everything the player-facing UI may draw for one campaign frame."""

    campaign_id: str
    player_name: str
    life_stage_name: str
    date: CampaignDateView
    turn_index: int
    phase: Phase
    phase_name: str
    ap_remaining: int
    ap_total: int
    turn_label: str
    ap_label: str
    campaign_finished: bool
    can_advance_phase: bool
    can_end_turn: bool
    map: MapView
