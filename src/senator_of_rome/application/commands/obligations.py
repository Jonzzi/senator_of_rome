"""Player commands for scheduled obligations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from senator_of_rome.application.commands.base import Command
from senator_of_rome.core.ids import require_id


@dataclass(frozen=True, slots=True)
class CompleteObligation(Command):
    """Fulfil one open obligation before its deadline."""

    obligation_id: str
    command_type: ClassVar[str] = "complete_obligation"

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "obligation_id",
            require_id(self.obligation_id, field="command.obligation_id"),
        )

    def to_payload(self) -> dict[str, object]:
        return {"obligation_id": self.obligation_id}
