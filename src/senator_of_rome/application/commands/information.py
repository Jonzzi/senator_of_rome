"""Player commands for messages, letters and content actions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from senator_of_rome.application.commands.base import Command
from senator_of_rome.core.ids import require_id


@dataclass(frozen=True, slots=True)
class ReadMessage(Command):
    """Open one queued message."""

    message_id: str
    command_type: ClassVar[str] = "read_message"

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "message_id",
            require_id(self.message_id, field="command.message_id"),
        )

    def to_payload(self) -> dict[str, object]:
        return {"message_id": self.message_id}


@dataclass(frozen=True, slots=True)
class AnswerMessage(Command):
    """Answer a message with one of its content-defined reply options."""

    message_id: str
    option_id: str
    command_type: ClassVar[str] = "answer_message"

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "message_id",
            require_id(self.message_id, field="command.message_id"),
        )
        object.__setattr__(
            self,
            "option_id",
            require_id(self.option_id, field="command.option_id"),
        )

    def to_payload(self) -> dict[str, object]:
        return {"message_id": self.message_id, "option_id": self.option_id}


@dataclass(frozen=True, slots=True)
class WriteLetter(Command):
    """Write a letter on one content-defined topic."""

    topic_id: str
    command_type: ClassVar[str] = "write_letter"

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "topic_id",
            require_id(self.topic_id, field="command.topic_id"),
        )

    def to_payload(self) -> dict[str, object]:
        return {"topic_id": self.topic_id}


@dataclass(frozen=True, slots=True)
class PerformAction(Command):
    """Perform a content-defined action available in the current phase."""

    action_id: str
    command_type: ClassVar[str] = "perform_action"

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "action_id",
            require_id(self.action_id, field="command.action_id"),
        )

    def to_payload(self) -> dict[str, object]:
        return {"action_id": self.action_id}
