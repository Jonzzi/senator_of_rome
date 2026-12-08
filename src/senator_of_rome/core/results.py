"""Explicit success/failure results for domain operations."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Generic, TypeVar, cast

from senator_of_rome.core._validation import require_str

T = TypeVar("T")
U = TypeVar("U")


@dataclass(frozen=True, slots=True)
class ErrorInfo:
    """Machine-readable failure information suitable for the UI layer."""

    code: str
    localization_key: str
    details: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "code", require_str(self.code, field="code"))
        object.__setattr__(
            self,
            "localization_key",
            require_str(self.localization_key, field="localization_key"),
        )
        object.__setattr__(self, "details", MappingProxyType(dict(self.details)))


class ResultUnwrapError(RuntimeError):
    """Raised when a failed result is unwrapped."""

    def __init__(self, error: ErrorInfo) -> None:
        super().__init__(f"{error.code}: {error.localization_key}")
        self.error: ErrorInfo = error


@dataclass(frozen=True, slots=True)
class Result(Generic[T]):
    """A value or a typed failure; never both and never neither."""

    _is_ok: bool
    _value: T | None = None
    _error: ErrorInfo | None = None

    def __post_init__(self) -> None:
        if self._is_ok:
            if self._error is not None:
                raise ValueError("a successful result cannot carry an error")
        else:
            if self._value is not None:
                raise ValueError("a failed result cannot carry a value")
            if self._error is None:
                raise ValueError("a failed result must carry an error")

    @classmethod
    def ok(cls, value: T) -> Result[T]:
        """Create a successful result."""
        return cls(True, value, None)

    @classmethod
    def fail(cls, error: ErrorInfo) -> Result[T]:
        """Create a failed result."""
        return cls(False, None, error)

    @property
    def is_ok(self) -> bool:
        """Return whether the operation succeeded."""
        return self._is_ok

    @property
    def is_err(self) -> bool:
        """Return whether the operation failed."""
        return not self._is_ok

    @property
    def error(self) -> ErrorInfo | None:
        """Return failure information, or ``None`` on success."""
        return self._error

    def unwrap(self) -> T:
        """Return the value or raise :class:`ResultUnwrapError`."""
        if not self._is_ok:
            raise ResultUnwrapError(cast(ErrorInfo, self._error))
        return cast(T, self._value)

    def unwrap_or(self, default: T) -> T:
        """Return the value, or ``default`` on failure."""
        if not self._is_ok:
            return default
        return cast(T, self._value)

    def map(self, operation: Callable[[T], U]) -> Result[U]:
        """Transform a successful value, preserving a failure."""
        if not self._is_ok:
            return Result.fail(cast(ErrorInfo, self._error))
        return Result.ok(operation(cast(T, self._value)))

    def __repr__(self) -> str:
        if self._is_ok:
            return f"Result.ok({self._value!r})"
        return f"Result.fail({self._error!r})"
