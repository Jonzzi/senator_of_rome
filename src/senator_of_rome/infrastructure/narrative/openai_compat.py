"""Minimal OpenAI-compatible chat completions client using stdlib urllib."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, cast

from senator_of_rome.core.ids import require_id

MAX_RESPONSE_BYTES = 1_000_000
RESERVED_REQUEST_FIELDS = frozenset({"model", "messages", "stream", "temperature", "max_tokens"})


class ChatClient(Protocol):
    """Narrow provider interface used by the narrator."""

    def complete(self, messages: Sequence[ChatMessage]) -> str: ...


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """One chat message sent to an OpenAI-compatible endpoint."""

    role: str
    content: str

    def __post_init__(self) -> None:
        if self.role not in {"system", "user", "assistant"}:
            raise ValueError(f"unsupported chat role: {self.role!r}")
        if not isinstance(self.content, str):
            raise TypeError("chat message content must be a str")


class LlmProviderError(RuntimeError):
    """A transport or protocol failure with a stable caller-facing code."""

    def __init__(self, code: str, *, retryable: bool, detail: str | None = None) -> None:
        self.code = require_id(code, field="llm.provider.error_code")
        self.retryable = retryable
        super().__init__(detail or code)


Transport = Callable[[urllib.request.Request, float], tuple[int, bytes]]


def _default_transport(request: urllib.request.Request, timeout: float) -> tuple[int, bytes]:
    with urllib.request.urlopen(request, timeout=timeout) as response:
        status = int(cast(int, getattr(response, "status", 200)))
        body = bytes(cast(bytes, response.read(MAX_RESPONSE_BYTES + 1)))
    return status, body


class OpenAiCompatibleClient:
    """Call ``POST {base_url}/chat/completions`` without extra dependencies."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str | None = None,
        timeout: float = 20.0,
        temperature: float = 0.2,
        max_tokens: int = 320,
        extra_body: Mapping[str, object] | None = None,
        transport: Transport | None = None,
    ) -> None:
        normalized_base = base_url.strip().rstrip("/")
        if not normalized_base:
            raise ValueError("base_url must not be empty")
        extra = {} if extra_body is None else dict(extra_body)
        for key in extra:
            if not isinstance(key, str) or not key.strip():
                raise ValueError("extra_body keys must be non-empty strings")
            if key in RESERVED_REQUEST_FIELDS:
                raise ValueError(f"extra_body must not override reserved request field {key!r}")
        self._endpoint = f"{normalized_base}/chat/completions"
        self._model = model
        self._api_key = api_key
        self._timeout = timeout
        self._temperature = temperature
        self._max_tokens = max_tokens
        self._extra_body = extra
        self._transport: Transport = _default_transport if transport is None else transport

    def complete(self, messages: Sequence[ChatMessage]) -> str:
        """Return the assistant message content or raise :class:`LlmProviderError`."""
        payload: dict[str, object] = dict(self._extra_body)
        payload.update(
            {
                "model": self._model,
                "messages": [
                    {"role": message.role, "content": message.content} for message in messages
                ],
                "temperature": self._temperature,
                "max_tokens": self._max_tokens,
                "stream": False,
            }
        )
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
        }
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        request = urllib.request.Request(
            self._endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        status, body = self._send(request)
        if not 200 <= status < 300:
            retryable = status == 429 or status >= 500
            raise LlmProviderError(
                "provider_http_error",
                retryable=retryable,
                detail=f"provider returned HTTP {status}",
            )
        if len(body) > MAX_RESPONSE_BYTES:
            raise LlmProviderError(
                "provider_response_too_large",
                retryable=False,
                detail="provider response exceeded size limit",
            )
        try:
            decoded = body.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise LlmProviderError(
                "provider_protocol_error",
                retryable=False,
                detail="provider response is not UTF-8",
            ) from exc
        try:
            data = json.loads(decoded)
        except json.JSONDecodeError as exc:
            raise LlmProviderError(
                "provider_protocol_error",
                retryable=False,
                detail="provider response is not valid JSON",
            ) from exc
        return _extract_content(data)

    def _send(self, request: urllib.request.Request) -> tuple[int, bytes]:
        try:
            return self._transport(request, self._timeout)
        except urllib.error.HTTPError as exc:
            retryable = exc.code == 429 or exc.code >= 500
            raise LlmProviderError(
                "provider_http_error",
                retryable=retryable,
                detail=f"provider returned HTTP {exc.code}",
            ) from exc
        except TimeoutError as exc:
            raise LlmProviderError(
                "provider_timeout",
                retryable=True,
                detail="provider request timed out",
            ) from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise LlmProviderError(
                    "provider_timeout",
                    retryable=True,
                    detail="provider request timed out",
                ) from exc
            raise LlmProviderError(
                "provider_unavailable",
                retryable=True,
                detail="provider is unreachable",
            ) from exc
        except OSError as exc:
            raise LlmProviderError(
                "provider_unavailable",
                retryable=True,
                detail="provider connection failed",
            ) from exc


def _extract_content(data: object) -> str:
    if not isinstance(data, dict):
        raise LlmProviderError(
            "provider_protocol_error",
            retryable=False,
            detail="provider response must be a JSON object",
        )
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise LlmProviderError(
            "provider_protocol_error",
            retryable=False,
            detail="provider response has no choices",
        )
    first = choices[0]
    if not isinstance(first, dict):
        raise LlmProviderError(
            "provider_protocol_error",
            retryable=False,
            detail="provider choice must be an object",
        )
    message = first.get("message")
    if not isinstance(message, dict):
        raise LlmProviderError(
            "provider_protocol_error",
            retryable=False,
            detail="provider choice has no message",
        )
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise LlmProviderError(
            "provider_protocol_error",
            retryable=False,
            detail="provider message has no text content",
        )
    return content
