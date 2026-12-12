"""Campaign end state: running or finished at a specific tick."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.time import Tick


class CampaignStatus(StrEnum):
    """Lifecycle of the whole campaign."""

    RUNNING = "running"
    FINISHED = "finished"


class EndgameReason(StrEnum):
    """Why the campaign ended."""

    CAMPAIGN_END = "campaign_end"
    GENS_EXTINCT = "gens_extinct"


@dataclass(slots=True)
class EndgameState:
    """Whether the campaign has reached its final tick or the gens died out.

    ``finished_tick`` is the last processed tick of a finished campaign. It is
    kept separate from ``state.tick`` so the saved date always stays inside the
    calendar and completion is unambiguous.
    """

    status: CampaignStatus = CampaignStatus.RUNNING
    finished_tick: Tick | None = None
    reason: EndgameReason | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.status, CampaignStatus):
            raise TypeError(
                f"endgame.status must be a CampaignStatus, got {type(self.status).__name__}"
            )
        if self.finished_tick is not None:
            tick = require_int(self.finished_tick, field="endgame.finished_tick")
            if tick < 0:
                raise ValueError(f"endgame.finished_tick must be non-negative, got {tick}")
            self.finished_tick = Tick(tick)
        if self.reason is not None and not isinstance(self.reason, EndgameReason):
            raise TypeError("endgame.reason must be an EndgameReason or None")
        if self.status is CampaignStatus.RUNNING:
            if self.finished_tick is not None:
                raise ValueError("a running campaign must not have endgame.finished_tick")
            if self.reason is not None:
                raise ValueError("a running campaign must not have endgame.reason")
        if self.status is CampaignStatus.FINISHED:
            if self.finished_tick is None:
                raise ValueError("a finished campaign must have endgame.finished_tick")
            if self.reason is None:
                raise ValueError("a finished campaign must have endgame.reason")

    @property
    def is_finished(self) -> bool:
        """Return whether the campaign is over."""
        return self.status is CampaignStatus.FINISHED

    @property
    def is_extinct(self) -> bool:
        """Return whether the campaign ended because the gens died out."""
        return self.reason is EndgameReason.GENS_EXTINCT

    def finish(
        self,
        tick: Tick | int,
        *,
        reason: EndgameReason = EndgameReason.CAMPAIGN_END,
    ) -> None:
        """Mark the campaign as finished at ``tick``."""
        if self.is_finished:
            raise ValueError("campaign is already finished")
        value = require_int(tick, field="endgame.finished_tick")
        if value < 0:
            raise ValueError(f"endgame.finished_tick must be non-negative, got {value}")
        if not isinstance(reason, EndgameReason):
            raise TypeError("endgame.reason must be an EndgameReason")
        self.status = CampaignStatus.FINISHED
        self.finished_tick = Tick(value)
        self.reason = reason
