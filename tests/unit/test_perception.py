from __future__ import annotations

from collections.abc import Mapping

from senator_of_rome.application.perception import (
    perceived_data,
    perceived_scalar,
    render_claim_text,
)
from senator_of_rome.application.ports.content import InformationRules
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.ids import ClaimId
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.information import Claim, ClaimDisplay, ClaimTruth, Secrecy


class _TextStub:
    def __init__(self, texts: Mapping[str, str], rules: InformationRules) -> None:
        self._texts = texts
        self._rules = rules

    @property
    def information_rules(self) -> InformationRules:
        return self._rules

    def text(self, key: str) -> str:
        return self._texts[key]


def _claim(
    *,
    data: Mapping[str, object],
    display: ClaimDisplay,
    statement_key: str = "test.statement",
) -> Claim:
    return Claim(
        id=ClaimId("claim_000001"),
        fact_id=None,
        statement_key=statement_key,
        subjects=(),
        data=data,
        truth=ClaimTruth.PARTIAL,
        secrecy=Secrecy.RESTRICTED,
        display=display,
        created_tick=Tick(0),
    )


def test_perceived_scalar_applies_exact_verbal_and_hidden_policies(
    registry: ContentRegistry,
) -> None:
    rules = registry.information_rules

    assert perceived_scalar(42, ClaimDisplay.EXACT, registry, rules) == "42"
    assert perceived_scalar(1, ClaimDisplay.VERBAL, registry, rules) == registry.text(
        "perception.verbal.low"
    )
    assert perceived_scalar(5, ClaimDisplay.VERBAL, registry, rules) == registry.text(
        "perception.verbal.medium"
    )
    assert perceived_scalar(9, ClaimDisplay.VERBAL, registry, rules) == registry.text(
        "perception.verbal.high"
    )
    assert perceived_scalar(9, ClaimDisplay.HIDDEN, registry, rules) == registry.text(
        "perception.hidden"
    )
    assert perceived_scalar(True, ClaimDisplay.EXACT, registry, rules) == registry.text(
        "perception.bool.yes"
    )
    assert perceived_scalar(False, ClaimDisplay.EXACT, registry, rules) == registry.text(
        "perception.bool.no"
    )


def test_perceived_data_localizes_every_value(registry: ContentRegistry) -> None:
    content = _TextStub(
        {
            "test.statement": "Урожай: {harvest}, гарнизон: {garrison}.",
            "perception.verbal.low": "низкий",
            "perception.verbal.medium": "средний",
            "perception.verbal.high": "высокий",
        },
        registry.information_rules,
    )
    claim = _claim(
        data={"harvest": 1, "garrison": 12},
        display=ClaimDisplay.VERBAL,
    )

    rendered = render_claim_text(claim, content, registry.information_rules)  # type: ignore[arg-type]

    assert rendered == "Урожай: низкий, гарнизон: высокий."


def test_render_claim_text_falls_back_to_the_raw_template(
    registry: ContentRegistry,
) -> None:
    content = _TextStub(
        {"test.statement": "Урожай: {missing}."},
        registry.information_rules,
    )
    claim = _claim(data={"harvest": 1}, display=ClaimDisplay.EXACT)

    rendered = render_claim_text(claim, content, registry.information_rules)  # type: ignore[arg-type]

    assert rendered == "Урожай: {missing}."


def test_perceived_data_returns_localized_strings(registry: ContentRegistry) -> None:
    claim = _claim(data={"harvest": 1, "flag": True}, display=ClaimDisplay.VERBAL)

    perceived = perceived_data(claim, registry, registry.information_rules)

    assert perceived == {
        "harvest": registry.text("perception.verbal.low"),
        "flag": registry.text("perception.bool.yes"),
    }
