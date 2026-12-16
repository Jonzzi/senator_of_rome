"""Typed commands and the command bus."""

from __future__ import annotations

from senator_of_rome.application.commands.base import Command
from senator_of_rome.application.commands.bus import CommandBus
from senator_of_rome.application.commands.dynasty import ArchiveMessage, WriteWill
from senator_of_rome.application.commands.handlers import (
    AdvancePhaseHandler,
    AnswerMessageHandler,
    ArchiveMessageHandler,
    CommandHandler,
    CompleteObligationHandler,
    EndTurnHandler,
    PerformActionHandler,
    ReadMessageHandler,
    WriteLetterHandler,
    WriteWillHandler,
)
from senator_of_rome.application.commands.information import (
    AnswerMessage,
    PerformAction,
    ReadMessage,
    WriteLetter,
)
from senator_of_rome.application.commands.obligations import CompleteObligation
from senator_of_rome.application.commands.outcome import CommandOutcome, CommandResult
from senator_of_rome.application.commands.system import AdvancePhase, EndTurn

__all__ = [
    "AdvancePhase",
    "AdvancePhaseHandler",
    "AnswerMessage",
    "AnswerMessageHandler",
    "ArchiveMessage",
    "ArchiveMessageHandler",
    "Command",
    "CommandBus",
    "CommandHandler",
    "CommandOutcome",
    "CommandResult",
    "CompleteObligation",
    "CompleteObligationHandler",
    "EndTurn",
    "EndTurnHandler",
    "PerformAction",
    "PerformActionHandler",
    "ReadMessage",
    "ReadMessageHandler",
    "WriteLetter",
    "WriteLetterHandler",
    "WriteWill",
    "WriteWillHandler",
]
