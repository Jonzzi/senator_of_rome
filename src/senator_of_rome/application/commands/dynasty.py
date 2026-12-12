"""Player commands that touch the dynasty."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from senator_of_rome.application.commands.base import Command
from senator_of_rome.core.ids import require_id


@dataclass(frozen=True, slots=True)
class WriteWill(Command):
    """Name a living relative as the active character's heir."""

    heir_id: str
    command_type: ClassVar[str] = "write_will"

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "heir_id",
            require_id(self.heir_id, field="command.heir_id"),
        )

    def to_payload(self) -> dict[str, object]:
        return {"heir_id": self.heir_id}


@dataclass(frozen=True, slots=True)
class ArchiveMessage(Command):
    """Keep one delivered letter in the family archive."""

    message_id: str
    command_type: ClassVar[str] = "archive_message"

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "message_id",
            require_id(self.message_id, field="command.message_id"),
        )

    def to_payload(self) -> dict[str, object]:
        return {"message_id": self.message_id}
