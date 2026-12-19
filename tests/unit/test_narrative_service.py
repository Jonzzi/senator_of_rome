from __future__ import annotations

from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.narrative_service import (
    NarrativeService,
    build_letter_narrative_request,
)
from senator_of_rome.application.ports.narrative import (
    NarrativeClaim,
    NarrativeFailure,
    NarrativePromise,
    NarrativeRequest,
    NarrativeResponse,
    NarrativeScene,
    NarrativeSource,
    NarrativeTone,
)
from senator_of_rome.application.resolvers.information import (
    deliver_due,
    schedule_message,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.infrastructure.narrative.template import TemplateNarrator


class _StaticNarrator:
    def __init__(
        self,
        response: NarrativeResponse | None = None,
        error: Exception | None = None,
    ) -> None:
        self.response = response
        self.error = error
        self.calls: list[NarrativeRequest] = []

    def narrate(self, request: NarrativeRequest) -> NarrativeResponse:
        self.calls.append(request)
        if self.error is not None:
            raise self.error
        assert self.response is not None
        return self.response


def _request() -> NarrativeRequest:
    return NarrativeRequest(
        scene=NarrativeScene.LETTER,
        fallback_text="Сенат ждёт ответа.",
        claims=(NarrativeClaim(id="claim_000001", text="Сенат ждёт ответа."),),
    )


def test_service_without_primary_uses_template_without_degradation() -> None:
    service = NarrativeService(primary=None, template=TemplateNarrator())

    result = service.narrate(_request())

    assert not service.llm_enabled
    assert result.source is NarrativeSource.TEMPLATE
    assert not result.degraded
    assert result.error_code is None
    assert result.response.text == "Сенат ждёт ответа."


def test_service_accepts_a_validated_llm_response() -> None:
    response = NarrativeResponse(
        text="Сенат ждёт твоего ответа.",
        tone=NarrativeTone.FORMAL,
        used_claim_ids=("claim_000001",),
        promises=(NarrativePromise.MEETING,),
    )
    primary = _StaticNarrator(response=response)
    service = NarrativeService(primary=primary, template=TemplateNarrator())

    result = service.narrate(_request())

    assert service.llm_enabled
    assert result.source is NarrativeSource.LLM
    assert not result.degraded
    assert result.error_code is None
    assert result.response is response
    assert len(primary.calls) == 1


def test_service_falls_back_on_provider_failure_and_reports_the_code() -> None:
    primary = _StaticNarrator(error=NarrativeFailure("provider_timeout"))
    service = NarrativeService(primary=primary, template=TemplateNarrator())

    result = service.narrate(_request())

    assert result.source is NarrativeSource.TEMPLATE
    assert result.degraded
    assert result.error_code == "provider_timeout"
    assert result.response.text == "Сенат ждёт ответа."


def test_service_falls_back_on_unexpected_provider_error() -> None:
    primary = _StaticNarrator(error=RuntimeError("boom"))
    service = NarrativeService(primary=primary, template=TemplateNarrator())

    result = service.narrate(_request())

    assert result.source is NarrativeSource.TEMPLATE
    assert result.degraded
    assert result.error_code == "provider_unexpected_error"


def test_service_rejects_a_response_with_unknown_claims() -> None:
    response = NarrativeResponse(text="Текст.", used_claim_ids=("claim_000099",))
    primary = _StaticNarrator(response=response)
    service = NarrativeService(primary=primary, template=TemplateNarrator())

    result = service.narrate(_request())

    assert result.source is NarrativeSource.TEMPLATE
    assert result.degraded
    assert result.error_code == "invalid_response"
    assert result.response.text == "Сенат ждёт ответа."


def _deliver_report(session: GameSession, registry: ContentRegistry) -> str:
    actor = session.state.dynasty.active_character_id
    message = schedule_message(
        session.state,
        registry.message_definition("test_harvest_report"),
        recipient=actor,
        delay_ticks=0,
    )
    deliver_due(
        session.state,
        actor_id=actor,
        tick=session.state.tick,
        rules=registry.information_rules,
    )
    return message.id


def test_letter_request_contains_only_perceived_claim_text_and_sender_card(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    message_id = _deliver_report(session, registry)
    message = session.state.information.message(message_id)

    request = build_letter_narrative_request(session.state, registry, message_id)

    assert request.scene is NarrativeScene.LETTER
    assert request.allowed_claim_ids == message.claim_ids
    assert request.fallback_text == (
        "Управляющий пишет из Остии: урожай скуден, запасов едва хватит до весны. "
        "Нужно решить, ждать ли цен или искать хлеб в другом месте."
    )
    assert request.claims[0].text == request.fallback_text
    assert request.npc is not None
    assert request.npc.id == "test_senator"
    assert request.npc.name == registry.text("correspondent.test_senator.name")
    assert request.scene_context == (
        registry.text("message_category.economic.name"),
        registry.text("channel.clientela.name"),
    )
    assert request.allowed_disclosures == ()
    assert request.constraints.language == "ru"
    assert request.constraints.max_chars >= len(request.fallback_text)


def test_letter_request_cannot_be_built_for_undelivered_messages(
    registry: ContentRegistry,
) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    actor = session.state.dynasty.active_character_id
    message = schedule_message(
        session.state,
        registry.message_definition("test_harvest_report"),
        recipient=actor,
        delay_ticks=3,
    )

    assert message.status.value == "scheduled"
    try:
        build_letter_narrative_request(session.state, registry, message.id)
    except ValueError as exc:
        assert "scheduled" in str(exc)
    else:
        raise AssertionError("scheduled message must not be narrated")


def test_narrating_a_letter_does_not_change_state_hash(registry: ContentRegistry) -> None:
    session = GameSession.new(registry, campaign_seed=7)
    message_id = _deliver_report(session, registry)
    request = build_letter_narrative_request(session.state, registry, message_id)
    before = session.state_hash()
    response = NarrativeResponse(
        text="Управляющий просит совета: хлеба до весны не хватит.",
        used_claim_ids=request.allowed_claim_ids,
    )
    service = NarrativeService(
        primary=_StaticNarrator(response=response),
        template=TemplateNarrator(),
    )

    result = service.narrate(request)

    assert result.source is NarrativeSource.LLM
    assert session.state_hash() == before
