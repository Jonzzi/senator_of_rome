"""Validated JSON envelope around a serialized campaign state."""

from __future__ import annotations

from datetime import datetime
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from senator_of_rome.application.journal import JOURNAL_TAIL_LIMIT

SaveFormat = Literal["senator_of_rome.save"]
SAVE_FORMAT: Final[SaveFormat] = "senator_of_rome.save"


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SaveDate(_StrictModel):
    """Human-readable mirror of the campaign tick stored in a save."""

    historical_year: int
    month: int = Field(ge=1, le=12)
    half: int = Field(ge=0, le=1)


class SaveEnvelope(_StrictModel):
    """Everything written to one save file.

    ``state`` is the full ``CampaignState``. The other fields are an index and
    a corruption/incompatibility guard; mirrored values are checked on load.
    """

    format: SaveFormat
    schema_version: int = Field(ge=1)
    content_version: str = Field(min_length=1)
    game_version: str = Field(min_length=1)
    campaign_id: str = Field(pattern=r"^campaign_[0-9a-f]{24}$")
    campaign_seed: int = Field(ge=0)
    turn: int = Field(ge=0)
    date: SaveDate
    state_hash: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    saved_at: datetime
    state: dict[str, object]
    journal: tuple[dict[str, object], ...] = Field(
        default_factory=tuple,
        max_length=JOURNAL_TAIL_LIMIT,
    )
