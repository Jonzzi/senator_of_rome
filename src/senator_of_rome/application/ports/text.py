"""Narrow localization port used by presentation adapters."""

from __future__ import annotations

from typing import Protocol


class TextPort(Protocol):
    """Read-only access to localized player-facing strings."""

    def text(self, key: str) -> str: ...
