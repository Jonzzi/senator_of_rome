"""Turn objective claim data into the words the player actually sees.

Perception is a policy, not formatting: the same integer can be exact, verbal,
hidden or delayed depending on the claim.  The UI never receives raw domain
numbers, only the localized strings built here.
"""

from __future__ import annotations

from senator_of_rome.application.ports.content import (
    ContentPort,
    InformationRules,
)
from senator_of_rome.domain.information.claims import Claim, ClaimDisplay
from senator_of_rome.domain.information.values import Scalar


def perceived_scalar(
    value: Scalar,
    display: ClaimDisplay,
    content: ContentPort,
    rules: InformationRules,
) -> str:
    """Return a localized rendering of one claim value."""
    if display is ClaimDisplay.HIDDEN:
        return content.text("perception.hidden")
    if isinstance(value, bool):
        return content.text("perception.bool.yes" if value else "perception.bool.no")
    if display is ClaimDisplay.VERBAL and isinstance(value, int):
        if value <= rules.quantity_low_max:
            return content.text("perception.verbal.low")
        if value >= rules.quantity_high_min:
            return content.text("perception.verbal.high")
        return content.text("perception.verbal.medium")
    return str(value)


def perceived_data(
    claim: Claim,
    content: ContentPort,
    rules: InformationRules,
) -> dict[str, str]:
    """Localize every numeric value in a claim according to its display policy."""
    return {
        key: perceived_scalar(value, claim.display, content, rules)
        for key, value in claim.data.items()
    }


def render_claim_text(
    claim: Claim,
    content: ContentPort,
    rules: InformationRules,
) -> str:
    """Localize a claim statement and substitute perceived values.

    Content validation guarantees that placeholders reference existing claim
    data; a malformed template falls back to the unfilled text instead of
    crashing the UI.
    """
    template = content.text(claim.statement_key)
    try:
        return template.format(**perceived_data(claim, content, rules))
    except (KeyError, IndexError, ValueError):
        return template
