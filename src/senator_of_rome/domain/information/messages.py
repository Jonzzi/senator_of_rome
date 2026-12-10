"""Messages carry claims through social channels with delays.

A message is an addressed, scheduled instance.  The same content definition can
produce many message instances, each with its own deterministic id.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import ClaimId, EntityRef, MessageId, require_id
from senator_of_rome.core.time import Tick


class MessageCategory(StrEnum):
    """Broad editorial category from Book 6."""

    OFFICIAL = "official"
    ADMINISTRATIVE = "administrative"
    MILITARY = "military"
    PERSONAL = "personal"
    ECONOMIC = "economic"
    RELIGIOUS = "religious"
    POLITICAL = "political"
    EXTERNAL = "external"
    RUMOR = "rumor"
    URGENT = "urgent"


class Channel(StrEnum):
    """The six social channels of Book 6."""

    FAMILIA = "familia"
    CLIENTELA = "clientela"
    AMICITIA = "amicitia"
    KIN = "kin"
    WOMEN = "women"
    PUBLIC_LIFE = "public_life"


class DeliveryMode(StrEnum):
    """How the message physically reaches its recipient."""

    LETTER = "letter"
    RUMOR = "rumor"
    PERSONAL = "personal"
    PUBLIC = "public"


class MessageStatus(StrEnum):
    """Lifecycle of a delivered message."""

    SCHEDULED = "scheduled"
    QUEUED = "queued"
    READ = "read"
    ANSWERED = "answered"
    LOST = "lost"


@dataclass(frozen=True, slots=True)
class Message:
    """One scheduled or delivered message instance."""

    id: MessageId
    kind: str
    category: MessageCategory
    sender: EntityRef | None
    recipient: str
    channel: Channel
    delivery: DeliveryMode
    claim_ids: tuple[ClaimId, ...]
    created_tick: Tick
    deliver_tick: Tick
    urgency: int
    importance: int
    reliability: int = 3
    status: MessageStatus = MessageStatus.SCHEDULED
    delivered_tick: Tick | None = None
    read_tick: Tick | None = None
    answered_tick: Tick | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", MessageId(require_id(self.id, field="message.id")))
        object.__setattr__(self, "kind", require_id(self.kind, field="message.kind"))
        if not isinstance(self.category, MessageCategory):
            raise TypeError(
                f"message.category must be a MessageCategory, got {type(self.category).__name__}"
            )
        if self.sender is not None and not isinstance(self.sender, EntityRef):
            raise TypeError("message.sender must be an EntityRef or None")
        object.__setattr__(
            self,
            "recipient",
            require_id(self.recipient, field="message.recipient"),
        )
        if not isinstance(self.channel, Channel):
            raise TypeError(f"message.channel must be a Channel, got {type(self.channel).__name__}")
        if not isinstance(self.delivery, DeliveryMode):
            raise TypeError(
                f"message.delivery must be a DeliveryMode, got {type(self.delivery).__name__}"
            )
        claims = tuple(self.claim_ids)
        if not claims:
            raise ValueError("message.claim_ids must not be empty")
        if len(set(claims)) != len(claims):
            raise ValueError("message.claim_ids must be unique")
        object.__setattr__(
            self,
            "claim_ids",
            tuple(ClaimId(require_id(claim_id, field="message.claim_ids")) for claim_id in claims),
        )
        created = require_int(self.created_tick, field="message.created_tick")
        deliver = require_int(self.deliver_tick, field="message.deliver_tick")
        if created < 0:
            raise ValueError(f"message.created_tick must be non-negative, got {created}")
        if deliver < created:
            raise ValueError(
                f"message.deliver_tick must not precede created_tick, got {deliver} < {created}"
            )
        object.__setattr__(self, "created_tick", Tick(created))
        object.__setattr__(self, "deliver_tick", Tick(deliver))
        urgency = require_int(self.urgency, field="message.urgency")
        importance = require_int(self.importance, field="message.importance")
        reliability = require_int(self.reliability, field="message.reliability")
        if not 1 <= urgency <= 4:
            raise ValueError(f"message.urgency must be in 1..4, got {urgency}")
        if not 1 <= importance <= 3:
            raise ValueError(f"message.importance must be in 1..3, got {importance}")
        if not 1 <= reliability <= 3:
            raise ValueError(f"message.reliability must be in 1..3, got {reliability}")
        object.__setattr__(self, "urgency", urgency)
        object.__setattr__(self, "importance", importance)
        object.__setattr__(self, "reliability", reliability)
        if not isinstance(self.status, MessageStatus):
            raise TypeError(
                f"message.status must be a MessageStatus, got {type(self.status).__name__}"
            )
        for name, value in (
            ("delivered_tick", self.delivered_tick),
            ("read_tick", self.read_tick),
            ("answered_tick", self.answered_tick),
        ):
            if value is None:
                continue
            tick = require_int(value, field=f"message.{name}")
            if tick < 0:
                raise ValueError(f"message.{name} must be non-negative, got {tick}")
            object.__setattr__(self, name, Tick(tick))
        self._validate_timestamps()

    def _validate_timestamps(self) -> None:
        if self.status is MessageStatus.SCHEDULED:
            if self.delivered_tick is not None:
                raise ValueError("a scheduled message cannot be delivered")
        elif self.status is MessageStatus.LOST:
            if self.delivered_tick is not None:
                raise ValueError("a lost message cannot be delivered")
        else:
            if self.delivered_tick is None:
                raise ValueError(f"a {self.status.value} message requires delivered_tick")
        if self.status is MessageStatus.READ and self.read_tick is None:
            raise ValueError("a read message requires read_tick")
        if self.status is MessageStatus.ANSWERED and self.answered_tick is None:
            raise ValueError("an answered message requires answered_tick")
        if self.status is MessageStatus.QUEUED and self.read_tick is not None:
            raise ValueError("a queued message cannot have read_tick")
        if self.status is MessageStatus.ANSWERED and self.read_tick is None:
            raise ValueError("an answered message requires read_tick")

    def priority(self, *, urgency_weight: int, importance_weight: int) -> int:
        """Return the deterministic delivery priority score."""
        return self.urgency * urgency_weight + self.importance * importance_weight
