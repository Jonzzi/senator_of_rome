"""System commands available before content actions exist."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from senator_of_rome.application.commands.base import Command


@dataclass(frozen=True, slots=True)
class AdvancePhase(Command):
    """Move to the next of the five fixed turn phases."""

    command_type: ClassVar[str] = "advance_phase"

    def to_payload(self) -> dict[str, object]:
        return {}


@dataclass(frozen=True, slots=True)
class EndTurn(Command):
    """Finish the current turn, burn ticks and start the next turn."""

    command_type: ClassVar[str] = "end_turn"

    def to_payload(self) -> dict[str, object]:
        return {}
