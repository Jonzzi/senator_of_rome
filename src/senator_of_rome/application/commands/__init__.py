"""Typed commands and the command bus."""

from __future__ import annotations

from senator_of_rome.application.commands.base import Command
from senator_of_rome.application.commands.bus import CommandBus
from senator_of_rome.application.commands.handlers import (
    AdvancePhaseHandler,
    AnswerMessageHandler,
    CommandHandler,
    EndTurnHandler,
    PerformActionHandler,
    ReadMessageHandler,
    WriteLetterHandler,
)
from senator_of_rome.application.commands.information import (
    AnswerMessage,
    PerformAction,
    ReadMessage,
    WriteLetter,
)
from senator_of_rome.application.commands.outcome import CommandOutcome, CommandResult
from senator_of_rome.application.commands.system import AdvancePhase, EndTurn

__all__ = [
    "AdvancePhase",
    "AdvancePhaseHandler",
    "AnswerMessage",
    "AnswerMessageHandler",
    "Command",
    "CommandBus",
    "CommandHandler",
    "CommandOutcome",
    "CommandResult",
    "EndTurn",
    "EndTurnHandler",
    "PerformAction",
    "PerformActionHandler",
    "ReadMessage",
    "ReadMessageHandler",
    "WriteLetter",
    "WriteLetterHandler",
]
