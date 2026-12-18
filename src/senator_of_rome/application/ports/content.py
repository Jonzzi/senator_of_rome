"""Application ports and small DTOs for static content."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Protocol

from senator_of_rome.application.ports.text import TextPort
from senator_of_rome.application.views.map_view import MapView
from senator_of_rome.core.ids import EntityRef, ScenarioId, require_id
from senator_of_rome.core.time import MONTHS_PER_YEAR, CampaignCalendar
from senator_of_rome.domain.dynasty.character import Character
from senator_of_rome.domain.dynasty.gens import Gens
from senator_of_rome.domain.dynasty.life_stage import LifeStage
from senator_of_rome.domain.dynasty.rules import DynastyRules
from senator_of_rome.domain.information.claims import ClaimDisplay, ClaimTruth
from senator_of_rome.domain.information.facts import Secrecy
from senator_of_rome.domain.information.messages import (
    Channel,
    DeliveryMode,
    MessageCategory,
)
from senator_of_rome.domain.information.values import (
    Scalar,
    normalize_entity_refs,
    normalize_scalar_mapping,
)
from senator_of_rome.domain.time.turn import Phase


@dataclass(frozen=True, slots=True)
class CalendarInfo:
    """Campaign calendar plus ordered month IDs for presentation."""

    calendar: CampaignCalendar
    month_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if len(self.month_ids) != MONTHS_PER_YEAR:
            raise ValueError(
                f"calendar must have {MONTHS_PER_YEAR} month ids, got {len(self.month_ids)}"
            )
        if len(set(self.month_ids)) != len(self.month_ids):
            raise ValueError("calendar month ids must be unique")


@dataclass(frozen=True, slots=True)
class TurnRules:
    """Turn-loop coefficients loaded from ``balance.yaml``."""

    ap_by_life_stage: Mapping[LifeStage, int]
    span_ticks_by_life_stage: Mapping[LifeStage, int]
    default_life_stage: LifeStage
    skip_personal_stress: int

    def __post_init__(self) -> None:
        for name, mapping in (
            ("ap_by_life_stage", self.ap_by_life_stage),
            ("span_ticks_by_life_stage", self.span_ticks_by_life_stage),
        ):
            missing = sorted(stage.value for stage in LifeStage if stage not in mapping)
            if missing:
                raise ValueError(f"{name} is missing life stages: {missing}")
            if any(value < 1 for value in mapping.values()):
                raise ValueError(f"{name} values must be positive")
            object.__setattr__(self, name, MappingProxyType(dict(mapping)))
        if not isinstance(self.default_life_stage, LifeStage):
            raise TypeError("default_life_stage must be a LifeStage")
        if self.skip_personal_stress < 0:
            raise ValueError("skip_personal_stress must be non-negative")

    def ap_for(self, stage: LifeStage) -> int:
        """Return base action points for a life stage."""
        try:
            return self.ap_by_life_stage[stage]
        except KeyError as exc:
            raise ValueError(f"no AP rule for life stage {stage.value}") from exc

    def span_for(self, stage: LifeStage) -> int:
        """Return the number of ticks consumed by one turn."""
        try:
            return self.span_ticks_by_life_stage[stage]
        except KeyError as exc:
            raise ValueError(f"no turn span rule for life stage {stage.value}") from exc


@dataclass(frozen=True, slots=True)
class InformationRules:
    """Information pipeline coefficients loaded from ``balance.yaml``."""

    queue_limit: int
    history_limit: int
    priority_urgency_weight: int
    priority_importance_weight: int
    quantity_low_max: int
    quantity_high_min: int

    def __post_init__(self) -> None:
        for name in (
            "queue_limit",
            "history_limit",
            "priority_urgency_weight",
            "priority_importance_weight",
            "quantity_low_max",
            "quantity_high_min",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"information.{name} must be an int")
            if value < 0:
                raise ValueError(f"information.{name} must be non-negative")
        if self.queue_limit < 1:
            raise ValueError("information.queue_limit must be positive")
        if self.quantity_high_min <= self.quantity_low_max:
            raise ValueError("information.quantity_high_min must exceed quantity_low_max")


@dataclass(frozen=True, slots=True)
class ObligationRules:
    """Obligation lifecycle coefficients loaded from ``balance.yaml``."""

    complete_cost_ap: int

    def __post_init__(self) -> None:
        if isinstance(self.complete_cost_ap, bool) or not isinstance(self.complete_cost_ap, int):
            raise TypeError("obligations.complete_cost_ap must be an int")
        if self.complete_cost_ap < 0:
            raise ValueError("obligations.complete_cost_ap must be non-negative")


@dataclass(frozen=True, slots=True)
class ScaleRules:
    """Thresholds that map raw values onto five verbal levels.

    ``level_for`` returns 1 for values below the first threshold and grows by
    one for every threshold the value reaches.
    """

    fama: tuple[int, ...]
    pietas: tuple[int, ...]
    reputation: tuple[int, ...]

    def __post_init__(self) -> None:
        for name in ("fama", "pietas", "reputation"):
            thresholds = tuple(getattr(self, name))
            if not thresholds:
                raise ValueError(f"scales.{name} must not be empty")
            if any(isinstance(value, bool) or not isinstance(value, int) for value in thresholds):
                raise TypeError(f"scales.{name} must contain ints")
            if any(
                first >= second for first, second in zip(thresholds, thresholds[1:], strict=False)
            ):
                raise ValueError(f"scales.{name} thresholds must be strictly increasing")
            object.__setattr__(self, name, thresholds)

    def level_for(self, scale: str, value: int) -> int:
        """Return the 1..5 verbal level for ``value`` on ``scale``."""
        try:
            thresholds = getattr(self, scale)
        except AttributeError as exc:
            raise ValueError(f"unknown scale: {scale!r}") from exc
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError("scale value must be an int")
        return 1 + sum(1 for threshold in thresholds if value >= threshold)


@dataclass(frozen=True, slots=True)
class CreateObligationEffect:
    """Create an open obligation with a relative deadline."""

    kind: str
    due_in_ticks: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", require_id(self.kind, field="effect.kind"))
        if isinstance(self.due_in_ticks, bool) or not isinstance(self.due_in_ticks, int):
            raise TypeError("effect.due_in_ticks must be an int")
        if self.due_in_ticks < 0:
            raise ValueError("effect.due_in_ticks must be non-negative")


@dataclass(frozen=True, slots=True)
class CreateFactEffect:
    """Record an objective fact immediately."""

    kind: str
    subjects: tuple[EntityRef, ...]
    data: Mapping[str, Scalar]
    secrecy: Secrecy = Secrecy.RESTRICTED

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", require_id(self.kind, field="effect.kind"))
        object.__setattr__(
            self,
            "subjects",
            normalize_entity_refs(self.subjects, field="effect.subjects"),
        )
        object.__setattr__(self, "data", normalize_scalar_mapping(self.data, field="effect.data"))
        if not isinstance(self.secrecy, Secrecy):
            raise TypeError("effect.secrecy must be a Secrecy")


@dataclass(frozen=True, slots=True)
class QueueMessageEffect:
    """Schedule a content-defined message for delivery."""

    message_id: str
    delay_ticks: int = 0
    recipient: str = "player"

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "message_id",
            require_id(self.message_id, field="effect.message_id"),
        )
        object.__setattr__(
            self,
            "recipient",
            require_id(self.recipient, field="effect.recipient"),
        )
        if isinstance(self.delay_ticks, bool) or not isinstance(self.delay_ticks, int):
            raise TypeError("effect.delay_ticks must be an int")
        if self.delay_ticks < 0:
            raise ValueError("effect.delay_ticks must be non-negative")


@dataclass(frozen=True, slots=True)
class AdjustApEffect:
    """Shift the current turn's remaining action points."""

    delta: int

    def __post_init__(self) -> None:
        if isinstance(self.delta, bool) or not isinstance(self.delta, int):
            raise TypeError("effect.delta must be an int")


Effect = CreateObligationEffect | CreateFactEffect | QueueMessageEffect | AdjustApEffect


@dataclass(frozen=True, slots=True)
class ClaimTemplate:
    """Content instructions for creating one fact and claim pair."""

    statement_key: str
    truth: ClaimTruth
    secrecy: Secrecy
    display: ClaimDisplay
    subjects: tuple[EntityRef, ...]
    data: Mapping[str, Scalar]
    fact_kind: str | None = None
    fact_data: Mapping[str, Scalar] = field(default_factory=lambda: MappingProxyType({}))

    def __post_init__(self) -> None:
        if not isinstance(self.statement_key, str) or not self.statement_key:
            raise TypeError("claim.statement_key must be a non-empty string")
        if not isinstance(self.truth, ClaimTruth):
            raise TypeError("claim.truth must be a ClaimTruth")
        if not isinstance(self.secrecy, Secrecy):
            raise TypeError("claim.secrecy must be a Secrecy")
        if not isinstance(self.display, ClaimDisplay):
            raise TypeError("claim.display must be a ClaimDisplay")
        object.__setattr__(
            self,
            "subjects",
            normalize_entity_refs(self.subjects, field="claim.subjects"),
        )
        object.__setattr__(self, "data", normalize_scalar_mapping(self.data, field="claim.data"))
        if self.fact_kind is not None:
            object.__setattr__(
                self,
                "fact_kind",
                require_id(self.fact_kind, field="claim.fact_kind"),
            )
        object.__setattr__(
            self,
            "fact_data",
            normalize_scalar_mapping(self.fact_data, field="claim.fact_data"),
        )
        if self.fact_kind is None and self.fact_data:
            raise ValueError("claim.fact_data requires claim.fact_kind")


@dataclass(frozen=True, slots=True)
class ReplyDefinition:
    """One reply option attached to a message."""

    id: str
    cost_ap: int
    effects: tuple[Effect, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", require_id(self.id, field="reply.id"))
        if isinstance(self.cost_ap, bool) or not isinstance(self.cost_ap, int):
            raise TypeError("reply.cost_ap must be an int")
        if self.cost_ap < 0:
            raise ValueError("reply.cost_ap must be non-negative")
        object.__setattr__(self, "effects", tuple(self.effects))


@dataclass(frozen=True, slots=True)
class MessageDefinition:
    """Content definition of one kind of message."""

    id: str
    category: MessageCategory
    channel: Channel
    delivery: DeliveryMode
    claim: ClaimTemplate
    replies: tuple[ReplyDefinition, ...]
    sender_id: str | None = None
    urgency: int = 2
    importance: int = 2
    reliability: int = 2

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", require_id(self.id, field="message.id"))
        if not isinstance(self.category, MessageCategory):
            raise TypeError("message.category must be a MessageCategory")
        if not isinstance(self.channel, Channel):
            raise TypeError("message.channel must be a Channel")
        if not isinstance(self.delivery, DeliveryMode):
            raise TypeError("message.delivery must be a DeliveryMode")
        if not isinstance(self.claim, ClaimTemplate):
            raise TypeError("message.claim must be a ClaimTemplate")
        if self.sender_id is not None:
            object.__setattr__(
                self,
                "sender_id",
                require_id(self.sender_id, field="message.sender_id"),
            )
        for name, value, maximum in (
            ("urgency", self.urgency, 4),
            ("importance", self.importance, 3),
            ("reliability", self.reliability, 3),
        ):
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"message.{name} must be an int")
            if not 1 <= value <= maximum:
                raise ValueError(f"message.{name} must be in 1..{maximum}")
        replies = tuple(self.replies)
        seen: set[str] = set()
        for reply in replies:
            if not isinstance(reply, ReplyDefinition):
                raise TypeError("message.replies must contain ReplyDefinition values")
            if reply.id in seen:
                raise ValueError(f"duplicate reply id in message {self.id}: {reply.id}")
            seen.add(reply.id)
        object.__setattr__(self, "replies", replies)


@dataclass(frozen=True, slots=True)
class ActionDefinition:
    """Content definition of a phase-bound action."""

    id: str
    phase: Phase
    cost_ap: int
    effects: tuple[Effect, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", require_id(self.id, field="action.id"))
        if not isinstance(self.phase, Phase):
            raise TypeError("action.phase must be a Phase")
        if isinstance(self.cost_ap, bool) or not isinstance(self.cost_ap, int):
            raise TypeError("action.cost_ap must be an int")
        if self.cost_ap < 0:
            raise ValueError("action.cost_ap must be non-negative")
        object.__setattr__(self, "effects", tuple(self.effects))


@dataclass(frozen=True, slots=True)
class LetterTopicDefinition:
    """Content definition of a letter the player may write."""

    id: str
    recipient_id: str
    cost_ap: int
    reply_message_id: str
    reply_delay_ticks: int = 1

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", require_id(self.id, field="letter_topic.id"))
        object.__setattr__(
            self,
            "recipient_id",
            require_id(self.recipient_id, field="letter_topic.recipient_id"),
        )
        object.__setattr__(
            self,
            "reply_message_id",
            require_id(self.reply_message_id, field="letter_topic.reply_message_id"),
        )
        if isinstance(self.cost_ap, bool) or not isinstance(self.cost_ap, int):
            raise TypeError("letter_topic.cost_ap must be an int")
        if self.cost_ap < 0:
            raise ValueError("letter_topic.cost_ap must be non-negative")
        if isinstance(self.reply_delay_ticks, bool) or not isinstance(self.reply_delay_ticks, int):
            raise TypeError("letter_topic.reply_delay_ticks must be an int")
        if self.reply_delay_ticks < 0:
            raise ValueError("letter_topic.reply_delay_ticks must be non-negative")


@dataclass(frozen=True, slots=True)
class ScenarioMessageStart:
    """One content message scheduled at the start of a scenario."""

    message_id: str
    delay_ticks: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "message_id",
            require_id(self.message_id, field="scenario.start_messages.message"),
        )
        if isinstance(self.delay_ticks, bool) or not isinstance(self.delay_ticks, int):
            raise TypeError("scenario.start_messages.delay_ticks must be an int")
        if self.delay_ticks < 0:
            raise ValueError("scenario.start_messages.delay_ticks must be non-negative")


@dataclass(frozen=True, slots=True)
class ScenarioStart:
    """The starting political situation in a presentation-independent form."""

    id: ScenarioId
    start_tick: int
    independent_color: str
    controllers: Mapping[str, str]
    contested: tuple[str, ...]
    playable_power_id: str
    messages: tuple[ScenarioMessageStart, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", ScenarioId(require_id(self.id, field="scenario.id")))
        if self.start_tick < 0:
            raise ValueError("start_tick must be non-negative")
        if not self.controllers:
            raise ValueError("scenario must define at least one province controller")
        object.__setattr__(
            self,
            "playable_power_id",
            require_id(self.playable_power_id, field="scenario.playable_power_id"),
        )
        controllers = {
            require_id(province_id, field="scenario.controllers.key"): require_id(
                controller_id,
                field=f"scenario.controllers[{province_id}]",
            )
            for province_id, controller_id in self.controllers.items()
        }
        object.__setattr__(self, "controllers", MappingProxyType(controllers))
        object.__setattr__(self, "contested", tuple(sorted(set(self.contested))))
        messages = tuple(self.messages)
        for message in messages:
            if not isinstance(message, ScenarioMessageStart):
                raise TypeError("scenario.start_messages must contain ScenarioMessageStart values")
        object.__setattr__(self, "messages", messages)


@dataclass(frozen=True, slots=True)
class NamePool:
    """Localization-key suffixes for procedural names of one gens."""

    gens_id: str
    male: tuple[str, ...]
    female: tuple[str, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "gens_id", require_id(self.gens_id, field="name_pool.gens_id"))
        for name in ("male", "female"):
            entries = tuple(getattr(self, name))
            if not entries:
                raise ValueError(f"name_pool.{name} must not be empty")
            for entry in entries:
                require_id(entry, field=f"name_pool.{name}")
            object.__setattr__(self, name, entries)

    def key_for(self, sex: str, index: int) -> str:
        """Return the full localization key for one pool entry."""
        entries = self.male if sex == "male" else self.female
        return f"name.{self.gens_id}.{sex}.{entries[index % len(entries)]}"


@dataclass(frozen=True, slots=True)
class DynastyDefinition:
    """One playable gens and its authored starting family tree."""

    gens: Gens
    characters: tuple[Character, ...]
    start_character_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.gens, Gens):
            raise TypeError("dynasty.gens must be a Gens")
        characters = tuple(self.characters)
        if not characters:
            raise ValueError("dynasty.characters must not be empty")
        for character in characters:
            if not isinstance(character, Character):
                raise TypeError("dynasty.characters must contain Character values")
            if character.gens_id != self.gens.id:
                raise ValueError(
                    f"character {character.id!r} does not belong to gens {self.gens.id!r}"
                )
        ids = {character.id for character in characters}
        if len(ids) != len(characters):
            raise ValueError("dynasty.characters must have unique ids")
        start = self.start_character_id
        if start is not None:
            start = require_id(start, field="dynasty.start_character_id")
            if start not in ids:
                raise ValueError(f"start character {start!r} is not in the dynasty")
        object.__setattr__(self, "characters", characters)
        object.__setattr__(self, "start_character_id", start)

    @property
    def id(self) -> str:
        """The gens id."""
        return self.gens.id

    def start_character(self) -> Character:
        """Return the content-defined default character."""
        if self.start_character_id is not None:
            for character in self.characters:
                if character.id == self.start_character_id:
                    return character
        living = [character for character in self.characters if character.alive]
        if not living:
            raise ValueError(f"dynasty {self.gens.id!r} has no living characters")
        return min(
            living, key=lambda character: (character.birth.chronological_key(), character.id)
        )


class ContentPort(TextPort, Protocol):
    """Read-only access to static content needed by the application layer."""

    @property
    def content_version(self) -> str: ...

    @property
    def schema_version(self) -> int: ...

    @property
    def calendar_info(self) -> CalendarInfo: ...

    @property
    def turn_rules(self) -> TurnRules: ...

    @property
    def information_rules(self) -> InformationRules: ...

    @property
    def dynasty_rules(self) -> DynastyRules: ...

    @property
    def obligation_rules(self) -> ObligationRules: ...

    @property
    def scale_rules(self) -> ScaleRules: ...

    def scenario_start(self) -> ScenarioStart: ...

    def dynasty_definitions(self) -> tuple[DynastyDefinition, ...]: ...

    def dynasty_definition(self, dynasty_id: str) -> DynastyDefinition: ...

    def name_pool(self, gens_id: str) -> NamePool: ...

    def trait_ids(self) -> tuple[str, ...]: ...

    def message_definition(self, message_id: str) -> MessageDefinition: ...

    def message_definitions(self) -> tuple[MessageDefinition, ...]: ...

    def action_definition(self, action_id: str) -> ActionDefinition: ...

    def action_definitions(self) -> tuple[ActionDefinition, ...]: ...

    def letter_topic(self, topic_id: str) -> LetterTopicDefinition: ...

    def letter_topics(self) -> tuple[LetterTopicDefinition, ...]: ...

    def build_map_view(
        self,
        *,
        known_provinces: Collection[str] | None = None,
        owners: Mapping[str, str] | None = None,
        contested: Collection[str] = (),
    ) -> MapView: ...
