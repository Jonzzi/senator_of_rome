"""Message scheduling and deterministic delivery."""

from __future__ import annotations

from collections.abc import Callable

from senator_of_rome.application.ports.content import (
    InformationRules,
    MessageDefinition,
)
from senator_of_rome.core.ids import (
    ClaimId,
    EntityKind,
    EntityRef,
    FactId,
    MessageId,
)
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.information.claims import Claim
from senator_of_rome.domain.information.facts import Fact, Secrecy
from senator_of_rome.domain.information.messages import Message, MessageStatus
from senator_of_rome.domain.information.state import InformationState
from senator_of_rome.domain.information.values import Scalar


def create_fact(
    state: CampaignState,
    *,
    kind: str,
    tick: Tick,
    subjects: tuple[EntityRef, ...] = (),
    data: dict[str, Scalar] | None = None,
    secrecy: Secrecy = Secrecy.RESTRICTED,
) -> Fact:
    """Create and register an objective fact with a deterministic id."""
    information = state.information
    fact = Fact(
        id=FactId(information.next_id("fact")),
        tick=tick,
        kind=kind,
        subjects=subjects,
        data={} if data is None else data,
        secrecy=secrecy,
    )
    information.add_fact(fact)
    return fact


def schedule_message(
    state: CampaignState,
    definition: MessageDefinition,
    *,
    recipient: str,
    delay_ticks: int,
    sender_id: str | None = None,
) -> Message:
    """Instantiate a content message, creating its fact and claim if needed."""
    information = state.information
    template = definition.claim
    fact_id: FactId | None = None
    if template.fact_kind is not None:
        fact = create_fact(
            state,
            kind=template.fact_kind,
            tick=state.tick,
            subjects=template.subjects,
            data=dict(template.fact_data) if template.fact_data else dict(template.data),
            secrecy=template.secrecy,
        )
        fact_id = fact.id

    claim = Claim(
        id=ClaimId(information.next_id("claim")),
        fact_id=fact_id,
        statement_key=template.statement_key,
        subjects=template.subjects,
        data=dict(template.data),
        truth=template.truth,
        secrecy=template.secrecy,
        display=template.display,
        created_tick=state.tick,
    )
    information.add_claim(claim)

    resolved_sender = definition.sender_id if sender_id is None else sender_id
    sender = (
        None
        if resolved_sender is None
        else EntityRef(kind=EntityKind.CHARACTER, entity_id=resolved_sender)
    )
    message = Message(
        id=MessageId(information.next_id("msg")),
        kind=definition.id,
        category=definition.category,
        sender=sender,
        recipient=recipient,
        channel=definition.channel,
        delivery=definition.delivery,
        claim_ids=(claim.id,),
        created_tick=state.tick,
        deliver_tick=Tick(state.tick + delay_ticks),
        urgency=definition.urgency,
        importance=definition.importance,
        reliability=definition.reliability,
        status=MessageStatus.SCHEDULED,
    )
    information.add_message(message)
    return message


def deliver_due(
    state: CampaignState,
    *,
    actor_id: str,
    tick: Tick,
    rules: InformationRules,
) -> tuple[Message, ...]:
    """Queue due messages by priority while the unread queue has room.

    Messages that do not fit stay scheduled and are retried on the next tick;
    priorities make the overflow deterministic and player-visible.
    """
    information = state.information
    capacity = rules.queue_limit - information.unread_count(actor_id)
    if capacity <= 0:
        return ()
    due = [
        message
        for message in information.messages_for(actor_id)
        if message.status is MessageStatus.SCHEDULED and message.deliver_tick <= tick
    ]
    ordered = sorted(
        due,
        key=lambda message: (
            -message.priority(
                urgency_weight=rules.priority_urgency_weight,
                importance_weight=rules.priority_importance_weight,
            ),
            message.deliver_tick,
            message.created_tick,
            message.id,
        ),
    )
    delivered: list[Message] = []
    for message in ordered[:capacity]:
        delivered.append(information.deliver(message.id, tick))
    return tuple(delivered)


def statement_texts(
    information: InformationState,
    message: Message,
    render: Callable[[Claim], str],
) -> tuple[str, ...]:
    """Render every claim of a message with the supplied callable."""
    texts: list[str] = []
    for claim_id in message.claim_ids:
        claim = information.claims[claim_id]
        texts.append(render(claim))
    return tuple(texts)
