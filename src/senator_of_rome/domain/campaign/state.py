"""The single mutable root of saved campaign state."""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.rng import RngStreamState
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.campaign.meta import CampaignMeta
from senator_of_rome.domain.dynasty.state import DynastyState
from senator_of_rome.domain.endgame.chronicle import ChronicleState
from senator_of_rome.domain.endgame.state import EndgameState
from senator_of_rome.domain.information.state import InformationState
from senator_of_rome.domain.obligations.state import ObligationsState
from senator_of_rome.domain.time.turn import TurnState
from senator_of_rome.domain.world.state import WorldState


@dataclass(slots=True)
class CampaignState:
    """Everything that is serialized into a campaign save.

    Static content (map, calendar, balance, localization) is deliberately not
    part of this object; only the mutable simulation state lives here.
    """

    meta: CampaignMeta
    tick: Tick
    turn: TurnState
    rng_streams: tuple[RngStreamState, ...]
    world: WorldState
    dynasty: DynastyState
    information: InformationState
    obligations: ObligationsState
    chronicle: ChronicleState
    endgame: EndgameState

    def __post_init__(self) -> None:
        if not isinstance(self.meta, CampaignMeta):
            raise TypeError("state.meta must be a CampaignMeta")
        tick = require_int(self.tick, field="state.tick")
        if tick < 0:
            raise ValueError(f"state.tick must be non-negative, got {tick}")
        if tick < self.meta.created_tick:
            raise ValueError("state.tick must not precede meta.created_tick")
        self.tick = Tick(tick)
        for field_name, expected in (
            ("turn", TurnState),
            ("world", WorldState),
            ("dynasty", DynastyState),
            ("information", InformationState),
            ("obligations", ObligationsState),
            ("chronicle", ChronicleState),
            ("endgame", EndgameState),
        ):
            if not isinstance(getattr(self, field_name), expected):
                raise TypeError(f"state.{field_name} must be a {expected.__name__}")
        if not isinstance(self.rng_streams, tuple):
            raise TypeError("state.rng_streams must be a tuple")
        for record in self.rng_streams:
            if not isinstance(record, dict):
                raise TypeError("state.rng_streams entries must be mappings")
        actor_id = self.dynasty.active_character_id
        if actor_id not in self.information.knowledge:
            raise ValueError(f"state has no knowledge for active actor {actor_id!r}")
        if self.turn.finished != self.endgame.is_finished:
            raise ValueError("state.turn.finished and state.endgame must agree")
