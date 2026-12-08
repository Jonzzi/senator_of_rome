"""Command outcomes and UI-safe command results."""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.application.views.player_view import PlayerView
from senator_of_rome.core.results import ErrorInfo


@dataclass(frozen=True, slots=True)
class CommandOutcome:
    """What a handler decided, before the view and journal are attached."""

    accepted: bool
    error: ErrorInfo | None = None
    autosave: bool = False
    warning: ErrorInfo | None = None

    def __post_init__(self) -> None:
        if self.accepted:
            if self.error is not None:
                raise ValueError("an accepted command cannot carry an error")
        else:
            if self.error is None:
                raise ValueError("a rejected command must carry an error")
            if self.autosave:
                raise ValueError("a rejected command cannot request autosave")

    @classmethod
    def ok(
        cls,
        *,
        autosave: bool = False,
        warning: ErrorInfo | None = None,
    ) -> CommandOutcome:
        """Create an accepted outcome."""
        return cls(accepted=True, autosave=autosave, warning=warning)

    @classmethod
    def reject(cls, error: ErrorInfo) -> CommandOutcome:
        """Create a rejected outcome carrying a UI-safe reason."""
        return cls(accepted=False, error=error)


@dataclass(frozen=True, slots=True)
class CommandResult:
    """The only command result the presentation layer receives.

    ``view`` is always freshly assembled from the current campaign state.
    ``autosave`` is an internal session hint; the UI may ignore it.
    """

    accepted: bool
    error: ErrorInfo | None
    view: PlayerView
    warning: ErrorInfo | None = None
    autosave: bool = False

    def __post_init__(self) -> None:
        if self.accepted and self.error is not None:
            raise ValueError("an accepted result cannot carry an error")
        if not self.accepted and self.error is None:
            raise ValueError("a rejected result must carry an error")
        if not self.accepted and self.autosave:
            raise ValueError("a rejected result cannot request autosave")
