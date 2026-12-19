"""OpenAI-compatible narrator with cache, retries and a circuit breaker."""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections.abc import Callable

from senator_of_rome.application.ports.narrative import (
    NARRATIVE_SCHEMA_VERSION,
    NarrativeCache,
    NarrativeFailure,
    NarrativeRequest,
    NarrativeResponse,
    NarrativeValidationError,
)
from senator_of_rome.core.serialization import canonical_json_bytes
from senator_of_rome.infrastructure.narrative.config import LlmConfig
from senator_of_rome.infrastructure.narrative.openai_compat import (
    ChatClient,
    ChatMessage,
    LlmProviderError,
)
from senator_of_rome.infrastructure.narrative.prompts import PromptPayload, build_prompt
from senator_of_rome.infrastructure.narrative.schema import parse_narrative_response

logger = logging.getLogger(__name__)

Clock = Callable[[], float]


class LlmNarrator:
    """Call the provider, validate its JSON and cache only validated output.

    Provider failures are raised as :class:`NarrativeFailure`; the application
    service owns the template fallback so every caller sees the same policy.
    """

    def __init__(
        self,
        *,
        config: LlmConfig,
        client: ChatClient,
        cache: NarrativeCache,
        clock: Clock = time.monotonic,
    ) -> None:
        self._config = config
        self._client = client
        self._cache = cache
        self._clock = clock
        self._breaker_lock = threading.Lock()
        self._consecutive_failures = 0
        self._open_until: float | None = None

    def narrate(self, request: NarrativeRequest) -> NarrativeResponse:
        if not isinstance(request, NarrativeRequest):
            raise TypeError("LlmNarrator expects a NarrativeRequest")
        prompt = build_prompt(request)
        cache_key = self._cache_key(prompt)
        cached = self._cache_get(cache_key)
        if cached is not None:
            try:
                request.validate_response(cached)
            except NarrativeValidationError:
                logger.warning("ignoring cached narrative that violates its request")
            else:
                return cached

        self._ensure_circuit_closed()
        attempts = self._config.max_retries + 1
        for attempt in range(attempts):
            try:
                content = self._client.complete(
                    (
                        ChatMessage(role="system", content=prompt.system),
                        ChatMessage(role="user", content=prompt.user),
                    )
                )
                response = parse_narrative_response(content)
                request.validate_response(response)
            except LlmProviderError as exc:
                if exc.retryable and attempt + 1 < attempts:
                    continue
                self._record_failure()
                raise NarrativeFailure(exc.code, str(exc)) from exc
            except NarrativeValidationError as exc:
                self._record_failure()
                raise NarrativeFailure("invalid_response", str(exc)) from exc
            self._cache_put(cache_key, response)
            self._record_success()
            return response
        raise NarrativeFailure("provider_unavailable")

    def _cache_key(self, prompt: PromptPayload) -> str:
        material = {
            "schema_version": NARRATIVE_SCHEMA_VERSION,
            "provider": self._config.provider,
            "base_url": self._config.base_url,
            "model": self._config.model,
            "system": prompt.system,
            "user": prompt.user,
        }
        return hashlib.sha256(canonical_json_bytes(material)).hexdigest()

    def _cache_get(self, key: str) -> NarrativeResponse | None:
        try:
            return self._cache.get(key)
        except Exception:
            logger.exception("narrative cache read failed")
            return None

    def _cache_put(self, key: str, response: NarrativeResponse) -> None:
        try:
            self._cache.put(key, response)
        except Exception:
            logger.exception("narrative cache write failed")

    def _ensure_circuit_closed(self) -> None:
        now = self._clock()
        with self._breaker_lock:
            if self._open_until is None:
                return
            if now < self._open_until:
                raise NarrativeFailure("circuit_open")
            self._open_until = None

    def _record_failure(self) -> None:
        now = self._clock()
        with self._breaker_lock:
            self._consecutive_failures += 1
            if (
                self._open_until is not None
                or self._consecutive_failures >= self._config.circuit_breaker.failure_threshold
            ):
                self._open_until = now + self._config.circuit_breaker.cooldown_seconds

    def _record_success(self) -> None:
        with self._breaker_lock:
            self._consecutive_failures = 0
            self._open_until = None
