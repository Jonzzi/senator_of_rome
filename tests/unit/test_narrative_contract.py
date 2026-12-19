from __future__ import annotations

import pytest

from senator_of_rome.application.ports.narrative import (
    NarrativeClaim,
    NarrativeConstraints,
    NarrativeNpcCard,
    NarrativePromise,
    NarrativeRequest,
    NarrativeResponse,
    NarrativeScene,
    NarrativeTone,
    NarrativeValidationError,
)
from senator_of_rome.infrastructure.narrative.template import TemplateNarrator


def _request(**overrides: object) -> NarrativeRequest:
    values: dict[str, object] = {
        "scene": NarrativeScene.LETTER,
        "fallback_text": "Сенат ждёт ответа.",
        "claims": (NarrativeClaim(id="claim_000001", text="Сенат ждёт ответа."),),
        "npc": NarrativeNpcCard(id="senate_secretary", name="Секретарь Сената"),
        "scene_context": ("Официальное", "Публичная жизнь"),
        "allowed_disclosures": (),
        "constraints": NarrativeConstraints(),
    }
    values.update(overrides)
    return NarrativeRequest(**values)  # type: ignore[arg-type]


def test_template_narrator_is_deterministic_and_returns_fallback() -> None:
    request = _request(
        constraints=NarrativeConstraints(tone=NarrativeTone.FORMAL),
    )
    narrator = TemplateNarrator()

    first = narrator.narrate(request)
    second = narrator.narrate(request)

    assert first == second
    assert first.text == request.fallback_text
    assert first.tone is NarrativeTone.FORMAL
    assert first.used_claim_ids == ()
    assert first.disclosures == ()
    assert first.promises == ()


def test_response_accepts_only_declared_claims_and_disclosures() -> None:
    request = _request(allowed_disclosures=("secret_000001",))
    response = NarrativeResponse(
        text="Сенат ждёт ответа, и я передам его слова.",
        tone=NarrativeTone.FORMAL,
        used_claim_ids=("claim_000001",),
        disclosures=("secret_000001",),
        promises=(NarrativePromise.SUPPORT,),
    )

    request.validate_response(response)

    with pytest.raises(NarrativeValidationError, match="unknown claims") as claim_error:
        request.validate_response(
            NarrativeResponse(text="Текст.", used_claim_ids=("claim_000009",))
        )
    assert claim_error.value.code == "invalid_response"

    with pytest.raises(NarrativeValidationError, match="unknown entries"):
        request.validate_response(NarrativeResponse(text="Текст.", disclosures=("secret_000009",)))


def test_response_text_must_fit_request_limit() -> None:
    request = _request(constraints=NarrativeConstraints(max_chars=10))

    with pytest.raises(NarrativeValidationError, match="max_chars"):
        request.validate_response(NarrativeResponse(text="Слишком длинный текст."))


def test_request_rejects_duplicate_claims_and_empty_fallback() -> None:
    claim = NarrativeClaim(id="claim_000001", text="Текст.")
    with pytest.raises(ValueError, match="unique ids"):
        _request(claims=(claim, claim))

    with pytest.raises(ValueError, match="fallback_text"):
        _request(fallback_text="   ")

    with pytest.raises(ValueError, match="allowed_disclosures"):
        _request(allowed_disclosures=("secret_000001", "secret_000001"))


def test_response_rejects_duplicates_and_unknown_vocabulary() -> None:
    with pytest.raises(ValueError, match="used_claim_ids"):
        NarrativeResponse(text="Текст.", used_claim_ids=("claim_000001", "claim_000001"))

    with pytest.raises(ValueError, match="promises"):
        NarrativeResponse(
            text="Текст.",
            promises=(NarrativePromise.SUPPORT, NarrativePromise.SUPPORT),
        )

    with pytest.raises(ValueError, match="text"):
        NarrativeResponse(text="  ")


def test_constraints_reject_unbounded_limits_and_non_latin_language() -> None:
    with pytest.raises(ValueError, match="max_chars"):
        NarrativeConstraints(max_chars=0)
    with pytest.raises(ValueError, match="max_chars"):
        NarrativeConstraints(max_chars=4001)
    with pytest.raises(ValueError, match="language"):
        NarrativeConstraints(language="ru-RU")
