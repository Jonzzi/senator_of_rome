"""Investigation skeletons attached to secrets."""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import SecretId, require_id
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.information.secrets import SecretLayer


@dataclass(frozen=True, slots=True)
class Investigation:
    """One actor's progress through the layers of a secret."""

    id: str
    secret_id: SecretId
    actor_id: str
    started_tick: Tick
    discovered_layers: tuple[SecretLayer, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", require_id(self.id, field="investigation.id"))
        object.__setattr__(
            self,
            "secret_id",
            SecretId(require_id(self.secret_id, field="investigation.secret_id")),
        )
        object.__setattr__(
            self,
            "actor_id",
            require_id(self.actor_id, field="investigation.actor_id"),
        )
        tick = require_int(self.started_tick, field="investigation.started_tick")
        if tick < 0:
            raise ValueError(f"investigation.started_tick must be non-negative, got {tick}")
        object.__setattr__(self, "started_tick", Tick(tick))
        layers = tuple(self.discovered_layers)
        for layer in layers:
            if not isinstance(layer, SecretLayer):
                raise TypeError("investigation.discovered_layers must contain SecretLayer values")
        if len(set(layers)) != len(layers):
            raise ValueError("investigation.discovered_layers must be unique")
        object.__setattr__(self, "discovered_layers", layers)
