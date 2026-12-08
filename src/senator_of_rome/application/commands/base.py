"""Command DTO base type."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar


class Command(ABC):
    """A player or system intention that can be dispatched to a handler."""

    command_type: ClassVar[str]

    @abstractmethod
    def to_payload(self) -> dict[str, object]:
        """Return the JSON-safe payload recorded in the command journal."""
