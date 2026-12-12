"""Command registry, validation boundary and journal integration."""

from __future__ import annotations

import logging
from collections.abc import Iterable

from senator_of_rome.application.commands.base import Command
from senator_of_rome.application.commands.handlers import CommandHandler
from senator_of_rome.application.commands.outcome import CommandResult
from senator_of_rome.application.journal import JOURNAL_TAIL_LIMIT, JournalEntry
from senator_of_rome.application.ports.content import ContentPort
from senator_of_rome.application.view_assembler import assemble_player_view
from senator_of_rome.application.views.player_view import PlayerView
from senator_of_rome.core.results import ErrorInfo
from senator_of_rome.core.rng import RngService
from senator_of_rome.core.serialization import state_hash as compute_state_hash
from senator_of_rome.domain.campaign.state import CampaignState

_LOGGER = logging.getLogger(__name__)

_UNKNOWN_COMMAND = ErrorInfo(
    code="unknown_command",
    localization_key="command.error.unknown",
)
_SESSION_BROKEN = ErrorInfo(
    code="session_broken",
    localization_key="command.error.session_broken",
)
_INTERNAL_ERROR = ErrorInfo(
    code="command_internal",
    localization_key="command.error.internal",
)


class CommandBus:
    """Dispatch typed commands, keep the journal and rebuild the player view.

    The bus is deliberately unaware of persistence. ``GameSession`` owns the
    save repository and uses the ``autosave`` hint in ``CommandResult``.
    """

    __slots__ = ("_broken", "_content", "_handlers", "_journal", "_rng")

    def __init__(
        self,
        content: ContentPort,
        rng: RngService,
        handlers: Iterable[CommandHandler],
        journal: Iterable[JournalEntry] = (),
    ) -> None:
        self._content = content
        self._rng = rng
        self._handlers: dict[type[Command], CommandHandler] = {}
        for handler in handlers:
            command_type = handler.command_type
            if not isinstance(command_type, type) or not issubclass(command_type, Command):
                raise TypeError(
                    f"handler {handler!r} must declare a Command subclass as command_type"
                )
            if command_type in self._handlers:
                raise ValueError(f"duplicate handler for command type {command_type.__name__}")
            self._handlers[command_type] = handler
        self._journal: list[JournalEntry] = list(journal)
        if len(self._journal) > JOURNAL_TAIL_LIMIT:
            self._journal = self._journal[-JOURNAL_TAIL_LIMIT:]
        self._broken = False

    @property
    def broken(self) -> bool:
        """Return whether an unexpected handler failure poisoned this session."""
        return self._broken

    @property
    def journal(self) -> tuple[JournalEntry, ...]:
        """Bounded journal tail, oldest first."""
        return tuple(self._journal)

    def execute(self, state: CampaignState, command: Command) -> CommandResult:
        """Validate, apply and journal ``command``; never returns raw exceptions."""
        if self._broken:
            return self._reject(state, _SESSION_BROKEN)

        handler = self._handlers.get(type(command))
        if handler is None:
            return self._reject(state, _UNKNOWN_COMMAND)

        self._sync_rng(state)
        before_hash = compute_state_hash(state)
        try:
            outcome = handler.handle(state, command)
        except Exception:
            self._broken = True
            _LOGGER.exception(
                "command %s failed for campaign seed %s",
                command.command_type,
                state.meta.campaign_seed,
            )
            return self._reject(state, _INTERNAL_ERROR)

        if not outcome.accepted:
            # Handlers validate before mutating, so a rejection leaves state intact.
            return CommandResult(
                accepted=False,
                error=outcome.error,
                view=self._view(state),
                warning=outcome.warning,
            )

        self._sync_rng(state)
        after_hash = compute_state_hash(state)
        self._journal.append(
            JournalEntry(
                sequence=self._next_sequence(),
                turn=state.turn.index,
                tick=state.tick,
                command_type=command.command_type,
                payload=command.to_payload(),
                actor_id=state.dynasty.active_character_id,
                state_hash_before=before_hash,
                state_hash_after=after_hash,
            )
        )
        if len(self._journal) > JOURNAL_TAIL_LIMIT:
            del self._journal[:-JOURNAL_TAIL_LIMIT]

        return CommandResult(
            accepted=True,
            error=None,
            view=self._view(state),
            warning=outcome.warning,
            autosave=outcome.autosave,
        )

    def _sync_rng(self, state: CampaignState) -> None:
        state.rng_streams = tuple(self._rng.snapshot())

    def _next_sequence(self) -> int:
        if not self._journal:
            return 1
        return self._journal[-1].sequence + 1

    def _view(self, state: CampaignState) -> PlayerView:
        return assemble_player_view(state, self._content)

    def _reject(self, state: CampaignState, error: ErrorInfo) -> CommandResult:
        return CommandResult(
            accepted=False,
            error=error,
            view=self._view(state),
        )
