"""Minimal dynasty state for the campaign skeleton.

Full character generation, family trees and succession arrive in the dynasty
stage; for now the campaign has one technical player actor so that turns and
views can be exercised end to end.
"""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.core.ids import CharacterId, GensId, require_id
from senator_of_rome.domain.dynasty.life_stage import LifeStage

PLAYER_ACTOR_ID = "player"


@dataclass(slots=True)
class PlayerState:
    """Technical player actor used until the real character system exists."""

    actor_id: str = PLAYER_ACTOR_ID
    gens_id: GensId | None = None
    character_id: CharacterId | None = None
    life_stage: LifeStage = LifeStage.FULL

    def __post_init__(self) -> None:
        object.__setattr__(self, "actor_id", require_id(self.actor_id, field="player.actor_id"))
        if self.gens_id is not None:
            object.__setattr__(
                self,
                "gens_id",
                GensId(require_id(self.gens_id, field="player.gens_id")),
            )
        if self.character_id is not None:
            object.__setattr__(
                self,
                "character_id",
                CharacterId(require_id(self.character_id, field="player.character_id")),
            )
        if not isinstance(self.life_stage, LifeStage):
            raise TypeError(
                f"player.life_stage must be a LifeStage, got {type(self.life_stage).__name__}"
            )


@dataclass(slots=True)
class DynastyState:
    """Dynasty slice of the campaign state."""

    player: PlayerState

    def __post_init__(self) -> None:
        if not isinstance(self.player, PlayerState):
            raise TypeError("dynasty.player must be a PlayerState")
