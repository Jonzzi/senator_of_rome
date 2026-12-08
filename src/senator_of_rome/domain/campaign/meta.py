"""Campaign identity and version metadata pinned at creation."""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.core._validation import require_int, require_str
from senator_of_rome.core.ids import CampaignId, ScenarioId, require_id
from senator_of_rome.core.time import Tick


@dataclass(frozen=True, slots=True)
class CampaignMeta:
    """Stable campaign identity and content version."""

    campaign_id: CampaignId
    campaign_seed: int
    scenario_id: ScenarioId
    content_version: str
    schema_version: int
    created_tick: Tick

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "campaign_id",
            CampaignId(require_id(self.campaign_id, field="meta.campaign_id")),
        )
        seed = require_int(self.campaign_seed, field="meta.campaign_seed")
        if seed < 0:
            raise ValueError(f"meta.campaign_seed must be non-negative, got {seed}")
        object.__setattr__(
            self,
            "scenario_id",
            ScenarioId(require_id(self.scenario_id, field="meta.scenario_id")),
        )
        object.__setattr__(
            self,
            "content_version",
            require_str(self.content_version, field="meta.content_version"),
        )
        schema_version = require_int(self.schema_version, field="meta.schema_version")
        if schema_version < 1:
            raise ValueError(f"meta.schema_version must be positive, got {schema_version}")
        created_tick = require_int(self.created_tick, field="meta.created_tick")
        if created_tick < 0:
            raise ValueError(f"meta.created_tick must be non-negative, got {created_tick}")
        object.__setattr__(self, "created_tick", Tick(created_tick))
