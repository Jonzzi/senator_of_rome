from __future__ import annotations

import pytest

from senator_of_rome.application.ports.content import CreateObligationEffect
from senator_of_rome.content.loader import ContentError
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.content.schema import QueueMessageEffectSpec
from senator_of_rome.content.validation import validate_information


def test_information_content_passes_cross_document_validation(
    registry: ContentRegistry,
) -> None:
    validate_information(
        registry.messages,
        registry.actions,
        registry.letters,
        balance=registry.balance,
        localization=registry.localization,
    )


def test_registry_converts_information_specs_into_application_dtos(
    registry: ContentRegistry,
) -> None:
    report = registry.message_definition("test_harvest_report")
    assert report.category.value == "economic"
    assert report.channel.value == "clientela"
    assert report.delivery.value == "letter"
    assert report.sender_id == "test_senator"
    assert report.claim.statement_key == "message.test_harvest_report.text"
    assert [reply.id for reply in report.replies] == ["thanks", "ignore"]
    assert isinstance(report.replies[0].effects[0], CreateObligationEffect)
    assert report.replies[0].effects[0].kind == "thank_test_senator"

    action = registry.action_definition("consult_rumors")
    assert action.phase.value == "personal"
    assert action.cost_ap == 1
    topic = registry.letter_topic("test_ask_harvest")
    assert topic.recipient_id == "test_senator"
    assert topic.reply_message_id == "test_harvest_reply"
    assert topic.reply_delay_ticks == 1


def test_information_validation_rejects_a_missing_localization_key(
    registry: ContentRegistry,
) -> None:
    message = registry.messages.messages[0]
    claim = message.claim.model_copy(update={"statement_key": "message.missing.text"})
    broken = registry.messages.model_copy(
        update={"messages": (message.model_copy(update={"claim": claim}),)}
    )

    with pytest.raises(ContentError, match="message.missing.text"):
        validate_information(
            broken,
            registry.actions,
            registry.letters,
            balance=registry.balance,
            localization=registry.localization,
        )


def test_information_validation_rejects_unknown_reply_messages(
    registry: ContentRegistry,
) -> None:
    topic = registry.letters.topics[0].model_copy(update={"reply_message": "no_such_message"})
    broken = registry.letters.model_copy(update={"topics": (topic,)})

    with pytest.raises(ContentError, match="unknown reply message"):
        validate_information(
            registry.messages,
            registry.actions,
            broken,
            balance=registry.balance,
            localization=registry.localization,
        )


def test_information_validation_rejects_unsupported_message_recipients(
    registry: ContentRegistry,
) -> None:
    action = registry.actions.actions[0].model_copy(
        update={
            "effects": (
                QueueMessageEffectSpec(
                    type="queue_message",
                    message_id="test_harvest_rumor",
                    recipient="someone_else",
                ),
            )
        }
    )
    broken = registry.actions.model_copy(update={"actions": (action,)})

    with pytest.raises(ContentError, match="is not supported"):
        validate_information(
            registry.messages,
            broken,
            registry.letters,
            balance=registry.balance,
            localization=registry.localization,
        )


def test_information_validation_rejects_inverted_quantity_thresholds(
    registry: ContentRegistry,
) -> None:
    information = registry.balance.information.model_copy(update={"quantity_high_min": 1})
    broken = registry.balance.model_copy(update={"information": information})

    with pytest.raises(ContentError, match="must be ordered"):
        validate_information(
            registry.messages,
            registry.actions,
            registry.letters,
            balance=broken,
            localization=registry.localization,
        )
