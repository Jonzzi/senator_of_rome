"""Validate and apply content-defined effects without partial mutation."""

from __future__ import annotations

from collections.abc import Sequence

from senator_of_rome.application.ports.content import (
    AdjustApEffect,
    ContentPort,
    CreateFactEffect,
    CreateObligationEffect,
    Effect,
    InformationRules,
    QueueMessageEffect,
)
from senator_of_rome.application.resolvers.information import (
    create_fact,
    deliver_due,
    schedule_message,
)
from senator_of_rome.core.results import ErrorInfo
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.obligations.state import Obligation, ObligationStatus

_QUEUE_FULL = ErrorInfo(
    code="queue_full",
    localization_key="command.error.queue_full",
)
_REPLY_MESSAGE_MISSING = ErrorInfo(
    code="reply_message_missing",
    localization_key="command.error.reply_message_missing",
)
_UNSUPPORTED_RECIPIENT = ErrorInfo(
    code="unsupported_recipient",
    localization_key="command.error.unsupported_recipient",
)


def resolve_recipient(state: CampaignState, recipient: str) -> str:
    """Resolve the content placeholder ``player`` to the active character.

    Content is authored before a campaign exists and cannot know the starting
    character's id, so ``player`` means "the person the player currently is".
    """
    if recipient == "player":
        return state.dynasty.active_character_id
    return recipient


class EffectError(Exception):
    """Raised when effects cannot be applied; carries a UI-safe reason."""

    def __init__(self, error: ErrorInfo) -> None:
        super().__init__(f"{error.code}: {error.localization_key}")
        self.error = error


def precheck_effects(
    state: CampaignState,
    effects: Sequence[Effect],
    content: ContentPort,
    rules: InformationRules,
    *,
    actor_id: str,
) -> None:
    """Reject invalid effects before any state changes."""
    immediate = sum(
        1
        for effect in effects
        if isinstance(effect, QueueMessageEffect) and effect.delay_ticks == 0
    )
    if immediate > 0:
        capacity = rules.queue_limit - state.information.unread_count(actor_id)
        if immediate > capacity:
            raise EffectError(_QUEUE_FULL)
    for effect in effects:
        if isinstance(effect, QueueMessageEffect):
            if resolve_recipient(state, effect.recipient) != actor_id:
                raise EffectError(_UNSUPPORTED_RECIPIENT)
            try:
                content.message_definition(effect.message_id)
            except KeyError as exc:
                raise EffectError(_REPLY_MESSAGE_MISSING) from exc


def precheck_message_schedule(
    state: CampaignState,
    message_id: str,
    content: ContentPort,
    rules: InformationRules,
    *,
    actor_id: str,
    delay_ticks: int,
) -> None:
    """Validate scheduling one message, including immediate queue capacity."""
    try:
        content.message_definition(message_id)
    except KeyError as exc:
        raise EffectError(_REPLY_MESSAGE_MISSING) from exc
    if delay_ticks == 0 and state.information.unread_count(actor_id) >= rules.queue_limit:
        raise EffectError(_QUEUE_FULL)


def apply_effects(
    state: CampaignState,
    effects: Sequence[Effect],
    content: ContentPort,
    rules: InformationRules,
    *,
    actor_id: str,
) -> None:
    """Apply effects in order and then deliver anything due this tick."""
    for effect in effects:
        if isinstance(effect, CreateObligationEffect):
            state.obligations.add(
                Obligation(
                    id=state.obligations.next_id(),
                    kind=effect.kind,
                    due_tick=Tick(state.tick + effect.due_in_ticks),
                    status=ObligationStatus.OPEN,
                )
            )
        elif isinstance(effect, CreateFactEffect):
            create_fact(
                state,
                kind=effect.kind,
                tick=state.tick,
                subjects=effect.subjects,
                data=dict(effect.data),
                secrecy=effect.secrecy,
            )
        elif isinstance(effect, QueueMessageEffect):
            definition = content.message_definition(effect.message_id)
            schedule_message(
                state,
                definition,
                recipient=resolve_recipient(state, effect.recipient),
                delay_ticks=effect.delay_ticks,
            )
        elif isinstance(effect, AdjustApEffect):
            state.turn.adjust_ap(effect.delta)
        else:  # pragma: no cover - the union is closed
            raise TypeError(f"unsupported effect: {type(effect).__name__}")
    deliver_due(state, actor_id=actor_id, tick=state.tick, rules=rules)
