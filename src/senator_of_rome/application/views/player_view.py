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
class ReplyOptionView:
    """One localized reply option the player may choose."""

    id: str
    label: str
    cost_ap: int
    ap_label: str
    enabled: bool


@dataclass(frozen=True, slots=True)
class LetterView:
    """One message as the player perceives it."""

    id: str
    sender: str
    category: str
    channel: str
    text: str
    status: str
    unread: bool
    can_read: bool
    replies: tuple[ReplyOptionView, ...]
    can_archive: bool = False
    archived: bool = False


@dataclass(frozen=True, slots=True)
class ActionView:
    """One content action available on the senator's desk."""

    id: str
    name: str
    description: str
    cost_ap: int
    ap_label: str
    enabled: bool
    result: str = ""


@dataclass(frozen=True, slots=True)
class LetterTopicView:
    """One letter topic the player may write about."""

    id: str
    name: str
    description: str
    recipient: str
    cost_ap: int
    ap_label: str
    enabled: bool


@dataclass(frozen=True, slots=True)
class StatView:
    """One visible capability rendered as a verbal level."""

    id: str
    name: str
    value: str


@dataclass(frozen=True, slots=True)
class ReputationView:
    """One audience's verbal opinion of the gens."""

    group: str
    value: str


@dataclass(frozen=True, slots=True)
class ObligationView:
    """One scheduled obligation with its localized deadline and status."""

    id: str
    kind_name: str
    due_label: str
    status_name: str
    is_open: bool
    can_complete: bool


@dataclass(frozen=True, slots=True)
class ChronicleEntryView:
    """One chronicle record as the player perceives it."""

    date_label: str
    text: str


@dataclass(frozen=True, slots=True)
class FamilyMemberView:
    """One relative as the player knows them: identity, position and traits."""

    id: str
    name: str
    age_label: str
    sex: str
    alive: bool
    is_active: bool
    traits: tuple[str, ...]
    father_name: str | None
    mother_name: str | None
    spouse_name: str | None
    status_name: str
    is_head_of_gens: bool
    office_name: str | None
    former_offices: tuple[str, ...]
    epithets: tuple[str, ...]
    stats: tuple[StatView, ...]
    death_age_label: str | None


@dataclass(frozen=True, slots=True)
class ArchiveEntryView:
    """One family archive record with its surviving text."""

    id: str
    kind_name: str
    title: str
    note: str
    date_label: str
    text: str


@dataclass(frozen=True, slots=True)
class WillView:
    """The active character's will and whether it can be rewritten."""

    heir_id: str
    heir_name: str
    written_label: str
    cost_ap: int
    ap_label: str
    enabled: bool


@dataclass(frozen=True, slots=True)
class HeirOptionView:
    """One living relative the player may name as heir."""

    id: str
    name: str
    age_label: str


@dataclass(frozen=True, slots=True)
class PlayerView:
    """Everything the player-facing UI may draw for one campaign frame."""

    campaign_id: str
    player_id: str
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
    letters: tuple[LetterView, ...] = ()
    actions: tuple[ActionView, ...] = ()
    letter_topics: tuple[LetterTopicView, ...] = ()
    unread_letters: int = 0
    gens_name: str = ""
    player_age: int = 0
    player_age_label: str = ""
    family: tuple[FamilyMemberView, ...] = ()
    archive: tuple[ArchiveEntryView, ...] = ()
    will: WillView | None = None
    heir_options: tuple[HeirOptionView, ...] = ()
    will_cost_ap: int = 0
    will_ap_label: str = ""
    can_write_will: bool = False
    endgame_reason: str | None = None
    social_class_name: str = ""
    gens_reputation: tuple[ReputationView, ...] = ()
    obligations: tuple[ObligationView, ...] = ()
    chronicle: tuple[ChronicleEntryView, ...] = ()
