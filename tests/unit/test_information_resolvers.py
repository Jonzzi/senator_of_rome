from __future__ import annotations

from dataclasses import replace

import pytest

from senator_of_rome.application.campaign_factory import create_campaign
from senator_of_rome.application.ports.content import (
    AdjustApEffect,
    ClaimTemplate,
    CreateFactEffect,
    CreateObligationEffect,
    MessageDefinition,
    QueueMessageEffect,
)
from senator_of_rome.application.resolvers.effects import (
    EffectError,
    apply_effects,
    precheck_effects,
)
from senator_of_rome.application.resolvers.information import (
    create_fact,
    deliver_due,
    schedule_message,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.ids import EntityKind, EntityRef
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.information import (
    ClaimDisplay,
    ClaimTruth,
    MessageStatus,
    Secrecy,
)
from senator_of_rome.domain.obligations.state import ObligationStatus


def _actor(state) -> str:  # type: ignore[no-untyped-def]
    return state.dynasty.active_character_id


PROVINCE_REF = (EntityRef(kind=EntityKind.PROVINCE, entity_id="ostia"),)


def _definition(
    registry: ContentRegistry,
    *,
    definition_id: str = "test_harvest_report",
    urgency: int = 2,
    importance: int = 2,
) -> MessageDefinition:
    base = registry.message_definition("test_harvest_report")
    return replace(
        base,
        id=definition_id,
        urgency=urgency,
        importance=importance,
    )


def _fill_queue(
    registry: ContentRegistry,
    state,
    *,
    count: int = 5,
) -> None:
    for index in range(count):
        schedule_message(
            state,
            _definition(registry, definition_id=f"test_queue_{index}"),
            recipient=_actor(state),
            delay_ticks=0,
        )
    deliver_due(
        state,
        actor_id=_actor(state),
        tick=state.tick,
        rules=registry.information_rules,
    )


def test_schedule_message_creates_a_claim_and_queues_it(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)

    message = schedule_message(
        state,
        registry.message_definition("test_harvest_report"),
        recipient=_actor(state),
        delay_ticks=0,
    )

    assert message.id == "msg_000001"
    assert message.claim_ids == ("claim_000001",)
    assert message.status is MessageStatus.SCHEDULED
    assert message.sender is not None
    assert message.sender.entity_id == "test_senator"
    assert state.information.facts == {}
    claim = state.information.claims["claim_000001"]
    assert claim.statement_key == "message.test_harvest_report.text"
    assert claim.data == {"harvest": "low"}

    delivered = deliver_due(
        state,
        actor_id=_actor(state),
        tick=Tick(0),
        rules=registry.information_rules,
    )

    assert tuple(item.id for item in delivered) == (message.id,)
    queued = state.information.message("msg_000001")
    assert queued.status is MessageStatus.QUEUED
    assert queued.delivered_tick == 0


def test_schedule_message_keeps_objective_fact_and_claim_distinct(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(registry, campaign_seed=7)
    base = registry.message_definition("test_harvest_report")
    template = ClaimTemplate(
        statement_key="message.test_harvest_report.text",
        truth=ClaimTruth.FALSE,
        secrecy=Secrecy.SECRET,
        display=ClaimDisplay.VERBAL,
        subjects=PROVINCE_REF,
        data={"harvest": "low"},
        fact_kind="harvest_reported",
        fact_data={"harvest": "high"},
    )
    definition = replace(base, id="test_distorted_report", claim=template)

    schedule_message(state, definition, recipient=_actor(state), delay_ticks=0)

    fact = state.information.facts["fact_000001"]
    claim = state.information.claims["claim_000001"]
    assert fact.kind == "harvest_reported"
    assert fact.data == {"harvest": "high"}
    assert fact.secrecy is Secrecy.SECRET
    assert claim.fact_id == fact.id
    assert claim.data == {"harvest": "low"}
    assert claim.truth is ClaimTruth.FALSE


def test_create_fact_uses_monotonic_deterministic_ids(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)

    first = create_fact(state, kind="test_event", tick=Tick(0))
    second = create_fact(state, kind="test_event", tick=Tick(0))

    assert first.id == "fact_000001"
    assert second.id == "fact_000002"
    assert state.information.sequences["fact"] == 2


def test_deliver_due_respects_the_queue_limit_and_priority(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(registry, campaign_seed=7)
    definitions = (
        _definition(registry, definition_id="test_priority_0", urgency=1, importance=1),
        _definition(registry, definition_id="test_priority_1", urgency=2, importance=1),
        _definition(registry, definition_id="test_priority_2", urgency=3, importance=1),
        _definition(registry, definition_id="test_priority_3", urgency=4, importance=1),
        _definition(registry, definition_id="test_priority_4", urgency=4, importance=3),
        _definition(registry, definition_id="test_priority_5", urgency=1, importance=3),
    )
    for definition in definitions:
        schedule_message(state, definition, recipient=_actor(state), delay_ticks=0)

    rules = replace(registry.information_rules, queue_limit=3)
    delivered = deliver_due(state, actor_id=_actor(state), tick=Tick(0), rules=rules)

    assert tuple(message.kind for message in delivered) == (
        "test_priority_4",
        "test_priority_3",
        "test_priority_2",
    )
    assert state.information.unread_count(_actor(state)) == 3
    statuses = [message.status for message in state.information.messages]
    assert statuses.count(MessageStatus.QUEUED) == 3
    assert statuses.count(MessageStatus.SCHEDULED) == 3

    state.information.mark_read(delivered[0].id, Tick(0))
    next_delivered = deliver_due(state, actor_id=_actor(state), tick=Tick(0), rules=rules)

    assert tuple(message.kind for message in next_delivered) == ("test_priority_1",)


def test_precheck_effects_rejects_a_full_immediate_queue(registry: ContentRegistry) -> None:
    state = create_campaign(registry, campaign_seed=7)
    _fill_queue(registry, state)
    rules = registry.information_rules

    with pytest.raises(EffectError) as excinfo:
        precheck_effects(
            state,
            (QueueMessageEffect(message_id="test_harvest_rumor", delay_ticks=0),),
            registry,
            rules,
            actor_id=_actor(state),
        )
    assert excinfo.value.error.code == "queue_full"

    precheck_effects(
        state,
        (QueueMessageEffect(message_id="test_harvest_rumor", delay_ticks=1),),
        registry,
        rules,
        actor_id=_actor(state),
    )


def test_precheck_effects_rejects_unknown_messages_and_recipients(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(registry, campaign_seed=7)
    rules = registry.information_rules

    with pytest.raises(EffectError) as missing:
        precheck_effects(
            state,
            (QueueMessageEffect(message_id="no_such_message"),),
            registry,
            rules,
            actor_id=_actor(state),
        )
    assert missing.value.error.code == "reply_message_missing"

    with pytest.raises(EffectError) as recipient:
        precheck_effects(
            state,
            (
                QueueMessageEffect(
                    message_id="test_harvest_rumor",
                    delay_ticks=1,
                    recipient="someone_else",
                ),
            ),
            registry,
            rules,
            actor_id=_actor(state),
        )
    assert recipient.value.error.code == "unsupported_recipient"


def test_apply_effects_creates_obligations_facts_and_clamps_ap(
    registry: ContentRegistry,
) -> None:
    state = create_campaign(registry, campaign_seed=7)

    apply_effects(
        state,
        (
            CreateObligationEffect(kind="test_duty", due_in_ticks=3),
            AdjustApEffect(delta=-1),
            CreateFactEffect(
                kind="test_event",
                subjects=PROVINCE_REF,
                data={"flag": True},
                secrecy=Secrecy.PUBLIC,
            ),
        ),
        registry,
        registry.information_rules,
        actor_id=_actor(state),
    )

    assert state.turn.ap_remaining == 2
    assert len(state.obligations.entries) == 1
    obligation = state.obligations.entries[0]
    assert obligation.id == "ob_000001"
    assert obligation.kind == "test_duty"
    assert obligation.due_tick == 3
    assert obligation.status is ObligationStatus.OPEN
    fact = state.information.facts["fact_000001"]
    assert fact.kind == "test_event"
    assert fact.data == {"flag": True}
    assert fact.secrecy is Secrecy.PUBLIC

    apply_effects(
        state,
        (AdjustApEffect(delta=99),),
        registry,
        registry.information_rules,
        actor_id=_actor(state),
    )
    assert state.turn.ap_remaining == state.turn.ap_total
