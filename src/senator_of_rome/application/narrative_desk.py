"""Desk use case for optional, non-blocking letter retelling.

The use case owns presentation state for narrative requests. It builds requests
from the live campaign on the main thread, runs only immutable requests in a
background runner and keeps its cache outside ``CampaignState`` and saves.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Iterable
from dataclasses import dataclass
from functools import partial

from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.narrative_service import (
    NarrativeResult,
    NarrativeService,
    build_letter_narrative_request,
)
from senator_of_rome.application.ports.narrative import (
    NarrativeRequest,
    NarrativeSource,
)
from senator_of_rome.application.ports.narrative_tasks import (
    NarrativeTaskOutcome,
    NarrativeTaskRunner,
)
from senator_of_rome.application.views.narrative_view import (
    LetterNarrativeView,
    NarrativeAvailability,
    NarrativeDeskState,
    NarrativeStatusView,
)
from senator_of_rome.core.serialization import canonical_json_bytes

logger = logging.getLogger(__name__)

MISCONFIGURED_NOTICE_KEY = "ui.desk.narrative.misconfigured"
GENERIC_REASON_KEY = "ui.desk.narrative.reason.generic"

REASON_KEYS: dict[str, str] = {
    "provider_timeout": "ui.desk.narrative.reason.provider_timeout",
    "provider_unavailable": "ui.desk.narrative.reason.provider_unavailable",
    "provider_http_error": "ui.desk.narrative.reason.provider_http_error",
    "provider_protocol_error": "ui.desk.narrative.reason.provider_protocol_error",
    "provider_response_too_large": "ui.desk.narrative.reason.provider_response_too_large",
    "invalid_response": "ui.desk.narrative.reason.invalid_response",
    "circuit_open": "ui.desk.narrative.reason.circuit_open",
    "missing_api_key": "ui.desk.narrative.reason.missing_api_key",
    "provider_unexpected_error": "ui.desk.narrative.reason.provider_unexpected_error",
}

_NON_RETRYABLE = frozenset({"missing_api_key"})


def reason_key_for(error_code: str | None) -> str:
    """Return the localization key for a narrative degradation reason."""
    if error_code is None:
        return GENERIC_REASON_KEY
    return REASON_KEYS.get(error_code, GENERIC_REASON_KEY)


def _is_retryable(error_code: str | None) -> bool:
    return error_code not in _NON_RETRYABLE


def _request_fingerprint(request: NarrativeRequest) -> str:
    return hashlib.sha256(canonical_json_bytes(request)).hexdigest()


@dataclass(slots=True)
class _Entry:
    fingerprint: str
    state: NarrativeDeskState
    task_key: str | None = None
    text: str = ""
    source: NarrativeSource | None = None
    reason_code: str | None = None


class LetterNarrativeUseCase:
    """Coordinate per-letter narrative state for the desk UI."""

    def __init__(
        self,
        *,
        session: GameSession,
        service: NarrativeService,
        runner: NarrativeTaskRunner | None = None,
        misconfigured_notice_key: str | None = None,
    ) -> None:
        if misconfigured_notice_key is not None and (
            not isinstance(misconfigured_notice_key, str) or not misconfigured_notice_key.strip()
        ):
            raise ValueError("misconfigured_notice_key must be a non-empty string or None")
        if misconfigured_notice_key is not None:
            availability = NarrativeAvailability.MISCONFIGURED
        elif service.llm_enabled:
            availability = NarrativeAvailability.ENABLED
        else:
            availability = NarrativeAvailability.DISABLED
        if availability is NarrativeAvailability.ENABLED and runner is None:
            raise ValueError("an enabled narrative service requires a task runner")
        self._session = session
        self._service = service
        self._runner = runner
        self._availability = availability
        self._misconfigured_notice_key = misconfigured_notice_key
        self._generation = 0
        self._scope = self._current_scope()
        self._entries: dict[str, _Entry] = {}
        self._active_tasks: dict[str, str] = {}
        self._closed = False

    @property
    def availability(self) -> NarrativeAvailability:
        return self._availability

    def status(self) -> NarrativeStatusView:
        """Return global narrative availability for the desk."""
        return NarrativeStatusView(
            availability=self._availability,
            notice_key=self._misconfigured_notice_key,
        )

    def for_letter(self, letter_id: str) -> LetterNarrativeView:
        """Return the current narrative view for one letter."""
        if self._availability is not NarrativeAvailability.ENABLED:
            return LetterNarrativeView(letter_id=letter_id)
        entry = self._entries.get(letter_id)
        if entry is None:
            return LetterNarrativeView(letter_id=letter_id, can_request=True)
        if entry.state is NarrativeDeskState.LOADING:
            return LetterNarrativeView(
                letter_id=letter_id,
                state=NarrativeDeskState.LOADING,
            )
        if entry.state is NarrativeDeskState.READY:
            return LetterNarrativeView(
                letter_id=letter_id,
                state=NarrativeDeskState.READY,
                text=entry.text,
                source=entry.source,
            )
        return LetterNarrativeView(
            letter_id=letter_id,
            state=NarrativeDeskState.DEGRADED,
            text=entry.text,
            source=entry.source,
            reason_code=entry.reason_code,
            reason_key=reason_key_for(entry.reason_code),
            can_retry=_is_retryable(entry.reason_code),
        )

    def request(self, letter_id: str) -> bool:
        """Start retelling one letter when it is not already loading/ready."""
        return self._start(letter_id, allow_degraded=False)

    def retry(self, letter_id: str) -> bool:
        """Retry a degraded letter if its failure reason is retryable."""
        entry = self._entries.get(letter_id)
        if (
            self._availability is not NarrativeAvailability.ENABLED
            or entry is None
            or entry.state is not NarrativeDeskState.DEGRADED
            or not _is_retryable(entry.reason_code)
        ):
            return False
        return self._start(letter_id, allow_degraded=True)

    def poll(self) -> bool:
        """Collect completed background tasks on the UI thread."""
        if self._runner is None or self._closed:
            return False
        changed = False
        for outcome in self._runner.poll():
            if self._apply_outcome(outcome):
                changed = True
        return changed

    def sync(self, visible_letter_ids: Iterable[str]) -> bool:
        """Detect scope changes and prune states for letters no longer visible."""
        changed = False
        scope = self._current_scope()
        if scope != self._scope:
            self._reset_scope(scope)
            changed = True
        visible = set(visible_letter_ids)
        for letter_id in sorted(set(self._entries) - visible):
            entry = self._entries.pop(letter_id)
            if entry.task_key is not None:
                self._active_tasks.pop(entry.task_key, None)
            changed = True
        return changed

    def reset(self) -> None:
        """Invalidate all states and ignore in-flight results from now on."""
        self._generation += 1
        self._scope = self._current_scope()
        self._entries.clear()
        self._active_tasks.clear()
        if self._runner is not None:
            self._runner.cancel_pending()

    def close(self) -> None:
        """Release background resources without waiting for a running request."""
        if self._closed:
            return
        self._closed = True
        self._generation += 1
        self._entries.clear()
        self._active_tasks.clear()
        if self._runner is not None:
            self._runner.cancel_pending()
            self._runner.close()

    # -- internals --------------------------------------------------------

    def _current_scope(self) -> tuple[str, str]:
        state = self._session.state
        return (
            str(state.meta.campaign_id),
            str(state.dynasty.active_character_id),
        )

    def _reset_scope(self, scope: tuple[str, str]) -> None:
        self._generation += 1
        self._scope = scope
        self._entries.clear()
        self._active_tasks.clear()
        if self._runner is not None:
            self._runner.cancel_pending()

    def _start(self, letter_id: str, *, allow_degraded: bool) -> bool:
        if (
            self._closed
            or self._availability is not NarrativeAvailability.ENABLED
            or self._runner is None
        ):
            return False
        try:
            request = build_letter_narrative_request(
                self._session.state,
                self._session.content,
                letter_id,
            )
        except (KeyError, ValueError):
            return False
        fingerprint = _request_fingerprint(request)
        existing = self._entries.get(letter_id)
        if existing is not None and existing.fingerprint == fingerprint:
            if existing.state in (NarrativeDeskState.LOADING, NarrativeDeskState.READY):
                return False
            if existing.state is NarrativeDeskState.DEGRADED and (
                not allow_degraded or not _is_retryable(existing.reason_code)
            ):
                return False
        elif existing is not None and existing.state is NarrativeDeskState.LOADING:
            return False

        if existing is not None and existing.task_key is not None:
            self._active_tasks.pop(existing.task_key, None)
        task_key = f"task_{self._generation}_{letter_id}_{fingerprint[:16]}"
        entry = _Entry(
            fingerprint=fingerprint,
            state=NarrativeDeskState.LOADING,
            task_key=task_key,
        )
        self._entries[letter_id] = entry
        self._active_tasks[task_key] = letter_id
        try:
            self._runner.submit(
                key=task_key,
                generation=self._generation,
                run=partial(self._service.narrate, request),
            )
        except Exception:
            logger.exception("cannot queue narrative request for %s", letter_id)
            self._active_tasks.pop(task_key, None)
            entry.state = NarrativeDeskState.DEGRADED
            entry.task_key = None
            entry.reason_code = "provider_unexpected_error"
            return False
        return True

    def _apply_outcome(self, outcome: NarrativeTaskOutcome) -> bool:
        if outcome.generation != self._generation:
            return False
        letter_id = self._active_tasks.pop(outcome.key, None)
        if letter_id is None:
            return False
        entry = self._entries.get(letter_id)
        if (
            entry is None
            or entry.task_key != outcome.key
            or entry.state is not NarrativeDeskState.LOADING
        ):
            return False
        entry.task_key = None
        if outcome.result is None:
            logger.warning(
                "narrative worker failed for %s: %s",
                letter_id,
                outcome.error or "unexpected_error",
            )
            entry.state = NarrativeDeskState.DEGRADED
            entry.reason_code = "provider_unexpected_error"
            return True
        result: NarrativeResult = outcome.result
        if result.source is NarrativeSource.LLM and not result.degraded:
            entry.state = NarrativeDeskState.READY
            entry.text = result.response.text
            entry.source = result.source
            entry.reason_code = None
        else:
            entry.state = NarrativeDeskState.DEGRADED
            entry.text = result.response.text
            entry.source = result.source
            entry.reason_code = result.error_code
        return True
