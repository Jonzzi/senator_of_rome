"""Events emitted by scheduled obligations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from senator_of_rome.core.events import DomainEvent
from senator_of_rome.core.ids import require_id


@dataclass(frozen=True, slots=True)
class ObligationExpired(DomainEvent):
    """An open obligation passed its due tick without being completed."""

    obligation_id: str
    kind: str
    event_type: ClassVar[str] = "obligation_expired"

    def __post_init__(self) -> None:
        DomainEvent.__post_init__(self)
        object.__setattr__(
            self,
            "obligation_id",
            require_id(self.obligation_id, field="obligation_expired.obligation_id"),
        )
        object.__setattr__(
            self,
            "kind",
            require_id(self.kind, field="obligation_expired.kind"),
        )
