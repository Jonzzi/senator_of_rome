"""Presentation-safe choices for starting a campaign.

The selection screen must not read content or domain objects directly. These
DTOs carry only localized labels and stable ids the UI may submit back through
``GameSession.new``/``restart``.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CharacterChoiceView:
    """One playable starting character."""

    id: str
    name: str
    age_label: str
    stage_name: str
    sex: str
    is_default: bool


@dataclass(frozen=True, slots=True)
class DynastyChoiceView:
    """One playable gens with its authored starting members."""

    id: str
    name: str
    law_name: str
    characters: tuple[CharacterChoiceView, ...]
    default_character_id: str
