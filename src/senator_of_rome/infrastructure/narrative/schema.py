"""Strict JSON schema for LLM narrative responses.

The model is allowed to return only the fields declared here. Unknown fields,
raw mechanics numbers or invented claim references are rejected before any
text can reach the player.
"""

from __future__ import annotations

import json
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictStr, ValidationError, field_validator

from senator_of_rome.application.ports.narrative import (
    NarrativePromise,
    NarrativeResponse,
    NarrativeTone,
    NarrativeValidationError,
)

_ID = Annotated[StrictStr, Field(min_length=1)]


class NarrativeResponsePayload(BaseModel):
    """Wire representation of one validated narrative response."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    text: StrictStr = Field(min_length=1)
    tone: NarrativeTone = NarrativeTone.NEUTRAL
    used_claim_ids: tuple[_ID, ...] = ()
    disclosures: tuple[_ID, ...] = ()
    promises: tuple[NarrativePromise, ...] = ()

    @field_validator("text")
    @classmethod
    def _text_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must not be blank")
        return value.strip()

    def to_response(self) -> NarrativeResponse:
        """Convert the wire payload into the application value object."""
        return NarrativeResponse(
            text=self.text,
            tone=self.tone,
            used_claim_ids=self.used_claim_ids,
            disclosures=self.disclosures,
            promises=self.promises,
        )

    @classmethod
    def from_response(cls, response: NarrativeResponse) -> NarrativeResponsePayload:
        """Build a cache-friendly wire payload from a validated response."""
        return cls(
            text=response.text,
            tone=response.tone,
            used_claim_ids=response.used_claim_ids,
            disclosures=response.disclosures,
            promises=response.promises,
        )


def parse_narrative_response(content: str) -> NarrativeResponse:
    """Parse a provider message into a response or raise a contract error.

    A single Markdown JSON fence is tolerated because local models commonly add
    one around otherwise valid JSON. Any other prose is rejected: narrative
    text must never be mined out of a free-form answer.
    """
    if not isinstance(content, str) or not content.strip():
        raise NarrativeValidationError("provider returned empty narrative content")
    candidate = content.strip()
    if candidate.startswith("```"):
        candidate = _strip_json_fence(candidate)
    try:
        data = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise NarrativeValidationError(f"provider returned invalid JSON: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise NarrativeValidationError("provider narrative JSON must be an object")
    try:
        payload = NarrativeResponsePayload.model_validate(data)
    except ValidationError as exc:
        raise NarrativeValidationError(f"provider narrative JSON failed schema: {exc}") from exc
    return payload.to_response()


def _strip_json_fence(value: str) -> str:
    lines = value.splitlines()
    if len(lines) < 2:
        return value
    opening = lines[0].strip().lower()
    if opening not in {"```", "```json"}:
        return value
    if lines[-1].strip() != "```":
        return value
    return "\n".join(lines[1:-1]).strip()
