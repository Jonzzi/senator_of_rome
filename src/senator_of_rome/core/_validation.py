"""Private validation helpers for core value objects."""

from __future__ import annotations


def require_int(value: object, *, field: str) -> int:
    """Return ``value`` as an int, rejecting bool and non-int values."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{field} must be an int, got {type(value).__name__}")
    return value


def require_str(value: object, *, field: str, allow_empty: bool = False) -> str:
    """Return ``value`` as a string, optionally rejecting an empty value."""
    if not isinstance(value, str):
        raise TypeError(f"{field} must be a str, got {type(value).__name__}")
    if not allow_empty and not value:
        raise ValueError(f"{field} must not be empty")
    return value
