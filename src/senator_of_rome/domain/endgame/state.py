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


@dataclass(slots=True)
class EndgameState:
    """Whether the campaign has reached its final tick.

    ``finished_tick`` is the last processed tick of a finished campaign. It is
    kept separate from ``state.tick`` so the saved date always stays inside the
    calendar and completion is unambiguous.
    """

    status: CampaignStatus = CampaignStatus.RUNNING
    finished_tick: Tick | None = None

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
        if self.status is CampaignStatus.RUNNING and self.finished_tick is not None:
            raise ValueError("a running campaign must not have endgame.finished_tick")
        if self.status is CampaignStatus.FINISHED and self.finished_tick is None:
            raise ValueError("a finished campaign must have endgame.finished_tick")

    @property
    def is_finished(self) -> bool:
        """Return whether the campaign is over."""
        return self.status is CampaignStatus.FINISHED

    def finish(self, tick: Tick | int) -> None:
        """Mark the campaign as finished at ``tick``."""
        if self.is_finished:
            raise ValueError("campaign is already finished")
        value = require_int(tick, field="endgame.finished_tick")
        if value < 0:
            raise ValueError(f"endgame.finished_tick must be non-negative, got {value}")
        self.status = CampaignStatus.FINISHED
        self.finished_tick = Tick(value)
