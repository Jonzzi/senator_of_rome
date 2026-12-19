"""Deterministic offline narrators."""

from __future__ import annotations

from senator_of_rome.application.ports.narrative import (
    NarrativeFailure,
    NarrativeRequest,
    NarrativeResponse,
)
from senator_of_rome.core.ids import require_id


class TemplateNarrator:
    """Always-available narrator that returns the localized fallback text."""

    def narrate(self, request: NarrativeRequest) -> NarrativeResponse:
        if not isinstance(request, NarrativeRequest):
            raise TypeError("TemplateNarrator expects a NarrativeRequest")
        return NarrativeResponse(
            text=request.fallback_text,
            tone=request.constraints.tone,
        )


class UnavailableNarrator:
    """A configured provider that cannot be used, e.g. because a key is absent."""

    def __init__(self, code: str) -> None:
        self._code = require_id(code, field="narrative.unavailable.code")

    def narrate(self, request: NarrativeRequest) -> NarrativeResponse:
        raise NarrativeFailure(self._code)
