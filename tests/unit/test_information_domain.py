from __future__ import annotations

import pytest

from senator_of_rome.core.ids import EntityKind, EntityRef
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.information import (
    Belief,
    Channel,
    Claim,
    ClaimDisplay,
    ClaimTruth,
    Confidence,
    DeliveryMode,
    Fact,
    InformationState,
    Investigation,
    KnowledgeState,
    Message,
    MessageCategory,
    MessageStatus,
    Secrecy,
    Secret,
    SecretLayer,
)

ACTOR = "player"
PROVINCE_REF = (EntityRef(kind=EntityKind.PROVINCE, entity_id="ostia"),)


def _knowledge(actor_id: str = ACTOR) -> KnowledgeState:
    return KnowledgeState(
        actor_id=actor_id,
        known_provinces=("ostia",),
        perceived_owners={"ostia": "rome"},
    )


def _fact(fact_id: str = "fact_000001") -> Fact:
    return Fact(
        id=fact_id,
        tick=Tick(0),
        kind="harvest_report",
        subjects=PROVINCE_REF,
        data={"harvest": "low"},
        secrecy=Secrecy.RESTRICTED,
    )


def _claim(claim_id: str = "claim_000001", *, fact_id: str | None = None) -> Claim:
    return Claim(
        id=claim_id,
        fact_id=fact_id,
        statement_key="message.test_harvest_report.text",
        subjects=PROVINCE_REF,
        data={"harvest": "low"},
        truth=ClaimTruth.TRUE,
        secrecy=Secrecy.RESTRICTED,
        display=ClaimDisplay.VERBAL,
        created_tick=Tick(0),
    )


def _message(
    message_id: str = "msg_000001",
    *,
    status: MessageStatus = MessageStatus.SCHEDULED,
    claim_ids: tuple[str, ...] = ("claim_000001",),
    created_tick: int = 0,
    deliver_tick: int = 0,
    urgency: int = 2,
    importance: int = 2,
    reliability: int = 2,
    delivered_tick: int | None = None,
    read_tick: int | None = None,
    answered_tick: int | None = None,
) -> Message:
    return Message(
        id=message_id,
        kind="test_harvest_report",
        category=MessageCategory.ECONOMIC,
        sender=EntityRef(kind=EntityKind.CHARACTER, entity_id="test_senator"),
        recipient=ACTOR,
        channel=Channel.CLIENTELA,
        delivery=DeliveryMode.LETTER,
        claim_ids=claim_ids,
        created_tick=Tick(created_tick),
        deliver_tick=Tick(deliver_tick),
        urgency=urgency,
        importance=importance,
        reliability=reliability,
        status=status,
        delivered_tick=None if delivered_tick is None else Tick(delivered_tick),
        read_tick=None if read_tick is None else Tick(read_tick),
        answered_tick=None if answered_tick is None else Tick(answered_tick),
    )


def _state(
    *,
    facts: dict[str, Fact] | None = None,
    claims: dict[str, Claim] | None = None,
    beliefs: tuple[Belief, ...] = (),
    messages: tuple[Message, ...] = (),
    secrets: dict[str, Secret] | None = None,
    investigations: dict[str, Investigation] | None = None,
    sequences: dict[str, int] | None = None,
) -> InformationState:
    return InformationState(
        knowledge={ACTOR: _knowledge()},
        facts={} if facts is None else facts,
        claims={} if claims is None else claims,
        beliefs=beliefs,
        messages=messages,
        secrets={} if secrets is None else secrets,
        investigations={} if investigations is None else investigations,
        sequences={} if sequences is None else sequences,
    )


def test_message_rejects_impossible_lifecycle() -> None:
    with pytest.raises(ValueError, match="requires read_tick"):
        _message(status=MessageStatus.READ, delivered_tick=0)
    with pytest.raises(ValueError, match="cannot have read_tick"):
        _message(status=MessageStatus.QUEUED, delivered_tick=0, read_tick=0)
    with pytest.raises(ValueError, match="cannot be delivered"):
        _message(delivered_tick=0)
    with pytest.raises(ValueError, match="requires delivered_tick"):
        _message(status=MessageStatus.ANSWERED, read_tick=0, answered_tick=0)
    with pytest.raises(ValueError, match="requires answered_tick"):
        _message(
            status=MessageStatus.ANSWERED,
            delivered_tick=0,
            read_tick=0,
        )


def test_message_rejects_out_of_range_priorities_and_time_travel() -> None:
    with pytest.raises(ValueError, match="urgency"):
        _message(urgency=0)
    with pytest.raises(ValueError, match="importance"):
        _message(importance=4)
    with pytest.raises(ValueError, match="reliability"):
        _message(reliability=0)
    with pytest.raises(ValueError, match="must not precede"):
        _message(created_tick=2, deliver_tick=1)
    with pytest.raises(ValueError, match="must not be empty"):
        _message(claim_ids=())


def test_information_state_rejects_broken_cross_references() -> None:
    with pytest.raises(ValueError, match="unknown fact"):
        _state(claims={"claim_000001": _claim(fact_id="fact_000009")})

    with pytest.raises(ValueError, match="unknown claim"):
        _state(
            claims={"claim_000001": _claim()},
            messages=(_message(claim_ids=("claim_000009",)),),
        )

    with pytest.raises(ValueError, match="unknown claim"):
        _state(
            claims={"claim_000001": _claim()},
            beliefs=(
                Belief(
                    id="belief_000001",
                    actor_id=ACTOR,
                    claim_id="claim_000009",
                    confidence=Confidence.LOW,
                    learned_tick=Tick(0),
                ),
            ),
        )

    with pytest.raises(ValueError, match="unknown fact"):
        _state(secrets={"secret_000001": Secret(id="secret_000001", fact_ids=("fact_000009",))})

    with pytest.raises(ValueError, match="unknown secret"):
        _state(
            investigations={
                "investigation_000001": Investigation(
                    id="investigation_000001",
                    secret_id="secret_000009",
                    actor_id=ACTOR,
                    started_tick=Tick(0),
                )
            }
        )


def test_information_state_rejects_duplicate_beliefs_and_messages() -> None:
    fact = _fact()
    claim = _claim(fact_id=fact.id)
    belief = Belief(
        id="belief_000001",
        actor_id=ACTOR,
        claim_id=claim.id,
        confidence=Confidence.HIGH,
        learned_tick=Tick(0),
    )
    with pytest.raises(ValueError, match="duplicate belief"):
        _state(
            facts={fact.id: fact},
            claims={claim.id: claim},
            beliefs=(belief, belief),
        )

    with pytest.raises(ValueError, match="duplicate message id"):
        _state(
            facts={fact.id: fact},
            claims={claim.id: claim},
            messages=(_message(), _message()),
        )


def test_message_lifecycle_is_deterministic_and_idempotent() -> None:
    fact = _fact()
    claim = _claim(fact_id=fact.id)
    state = _state(
        facts={fact.id: fact},
        claims={claim.id: claim},
        messages=(_message(), _message(message_id="msg_000002")),
    )

    delivered = state.deliver("msg_000001", Tick(0))
    assert delivered.status is MessageStatus.QUEUED
    assert delivered.delivered_tick == 0
    assert state.unread_count(ACTOR) == 1

    read = state.mark_read("msg_000001", Tick(0))
    assert read.status is MessageStatus.READ
    assert read.read_tick == 0
    assert state.mark_read("msg_000001", Tick(3)) is read
    assert state.unread_count(ACTOR) == 0

    answered = state.mark_answered("msg_000001", Tick(1))
    assert answered.status is MessageStatus.ANSWERED
    assert answered.read_tick == 0
    assert answered.answered_tick == 1
    with pytest.raises(ValueError, match="already answered"):
        state.mark_answered("msg_000001", Tick(2))

    lost = state.mark_lost("msg_000002")
    assert lost.status is MessageStatus.LOST
    with pytest.raises(ValueError, match="not scheduled"):
        state.deliver("msg_000002", Tick(0))


def test_prune_history_keeps_active_messages_and_newest_history() -> None:
    fact = _fact()
    claim = _claim(fact_id=fact.id)
    active = _message(
        "msg_000001",
        status=MessageStatus.QUEUED,
        delivered_tick=0,
    )
    history = tuple(
        _message(
            f"msg_{index:06d}",
            status=MessageStatus.ANSWERED,
            created_tick=index,
            deliver_tick=index,
            delivered_tick=index,
            read_tick=index,
            answered_tick=index,
        )
        for index in range(2, 6)
    )
    state = _state(
        facts={fact.id: fact},
        claims={claim.id: claim},
        messages=(active, *history),
    )

    removed = state.prune_history(3)

    assert removed == 2
    remaining = {message.id for message in state.messages}
    assert remaining == {"msg_000001", "msg_000004", "msg_000005"}

    assert state.prune_history(0) == 2
    assert {message.id for message in state.messages} == {"msg_000001"}


def test_next_id_uses_stored_sequences_and_validates_the_prefix() -> None:
    state = _state(sequences={"fact": 2})

    assert state.next_id("fact") == "fact_000003"
    assert state.next_id("claim") == "claim_000001"
    assert state.sequences == {"fact": 3, "claim": 1}
    with pytest.raises(ValueError, match="unknown information id prefix"):
        state.next_id("mystery")


def test_secret_normalizes_fact_ids_and_known_actors() -> None:
    secret = Secret(
        id="secret_000001",
        fact_ids=("fact_000002", "fact_000001"),
        layer=SecretLayer.NAMES,
        known_by=("test_senator", ACTOR),
    )

    assert secret.fact_ids == ("fact_000001", "fact_000002")
    assert secret.known_by == (ACTOR, "test_senator")
