"""Narrative orchestration and the letter request builder.

The service chooses an optional LLM narrator, enforces the request contract on
its output and always falls back to the deterministic template narrator. It is
side-effect free with respect to ``CampaignState``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from senator_of_rome.application.perception import render_claim_text
from senator_of_rome.application.ports.content import ContentPort
from senator_of_rome.application.ports.narrative import (
    DEFAULT_MAX_CHARS,
    MAX_RESPONSE_CHARS,
    NarrativeClaim,
    NarrativeConstraints,
    NarrativeFailure,
    NarrativeNpcCard,
    NarrativePort,
    NarrativeRequest,
    NarrativeResponse,
    NarrativeScene,
    NarrativeSource,
    NarrativeValidationError,
)
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.information.messages import MessageStatus

logger = logging.getLogger(__name__)

_VISIBLE_LETTER_STATUSES = frozenset(
    {MessageStatus.QUEUED, MessageStatus.READ, MessageStatus.ANSWERED}
)


@dataclass(frozen=True, slots=True)
class NarrativeResult:
    """A response plus its provenance and degradation status."""

    response: NarrativeResponse
    source: NarrativeSource
    degraded: bool = False
    error_code: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.response, NarrativeResponse):
            raise TypeError("narrative result response must be a NarrativeResponse")
        if not isinstance(self.source, NarrativeSource):
            raise TypeError("narrative result source must be a NarrativeSource")
        if not isinstance(self.degraded, bool):
            raise TypeError("narrative result degraded must be a bool")
        if self.error_code is not None and not isinstance(self.error_code, str):
            raise TypeError("narrative result error_code must be a str or None")


class NarrativeService:
    """Optional LLM narrative with an unconditional template fallback."""

    def __init__(self, *, primary: NarrativePort | None, template: NarrativePort) -> None:
        if primary is not None and not hasattr(primary, "narrate"):
            raise TypeError("primary narrator must implement narrate()")
        if not hasattr(template, "narrate"):
            raise TypeError("template narrator must implement narrate()")
        self._primary = primary
        self._template = template

    @property
    def llm_enabled(self) -> bool:
        """Return whether an optional LLM narrator is configured."""
        return self._primary is not None

    def narrate(self, request: NarrativeRequest) -> NarrativeResult:
        """Narrate one scene, falling back to the template on any failure."""
        if not isinstance(request, NarrativeRequest):
            raise TypeError("narrative service expects a NarrativeRequest")
        if self._primary is None:
            return NarrativeResult(
                self._template.narrate(request),
                NarrativeSource.TEMPLATE,
            )

        try:
            response = self._primary.narrate(request)
        except NarrativeFailure as exc:
            logger.warning("narrative fallback: %s", exc.code)
            return self._fallback(request, exc.code)
        except Exception:
            logger.exception("unexpected narrative provider failure")
            return self._fallback(request, "provider_unexpected_error")

        try:
            request.validate_response(response)
        except NarrativeValidationError as exc:
            logger.warning("narrative fallback: %s", exc.code)
            return self._fallback(request, exc.code)

        return NarrativeResult(response, NarrativeSource.LLM)

    def _fallback(self, request: NarrativeRequest, error_code: str) -> NarrativeResult:
        return NarrativeResult(
            self._template.narrate(request),
            NarrativeSource.TEMPLATE,
            degraded=True,
            error_code=error_code,
        )


def _correspondent_name(content: ContentPort, correspondent_id: str) -> str:
    try:
        return content.text(f"correspondent.{correspondent_id}.name")
    except KeyError:
        return content.text("ui.desk.unknown_sender")


def _text_or_empty(content: ContentPort, key: str) -> str:
    try:
        return content.text(key)
    except KeyError:
        return ""


def build_letter_narrative_request(
    state: CampaignState,
    content: ContentPort,
    message_id: str,
) -> NarrativeRequest:
    """Build a request from one visible letter and nothing else.

    Only the active character's delivered messages are accepted. The request
    contains perceived claim text, sender display data and localized category
    labels; fact truth, secrecy, subjects and world state are never copied.
    """
    message = state.information.message(message_id)
    actor_id = state.dynasty.active_character_id
    if message.recipient != actor_id:
        raise ValueError("cannot narrate a message addressed to another actor")
    if message.status not in _VISIBLE_LETTER_STATUSES:
        raise ValueError(f"cannot narrate a message with status {message.status.value}")

    claims = tuple(
        NarrativeClaim(
            id=claim_id,
            text=render_claim_text(
                state.information.claims[claim_id],
                content,
                content.information_rules,
            ),
        )
        for claim_id in message.claim_ids
    )
    fallback_text = "\n\n".join(claim.text for claim in claims)
    npc = None
    if message.sender is not None:
        npc = NarrativeNpcCard(
            id=message.sender.entity_id,
            name=_correspondent_name(content, message.sender.entity_id),
        )
    scene_context = (
        _text_or_empty(content, f"message_category.{message.category.value}.name"),
        _text_or_empty(content, f"channel.{message.channel.value}.name"),
    )
    max_chars = min(
        MAX_RESPONSE_CHARS,
        max(DEFAULT_MAX_CHARS, len(fallback_text) + 300),
    )
    return NarrativeRequest(
        scene=NarrativeScene.LETTER,
        fallback_text=fallback_text,
        claims=claims,
        npc=npc,
        scene_context=scene_context,
        constraints=NarrativeConstraints(max_chars=max_chars),
    )
