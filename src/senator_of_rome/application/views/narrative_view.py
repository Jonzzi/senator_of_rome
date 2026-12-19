"""Presentation-safe narrative state for the senator's desk."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from senator_of_rome.application.ports.narrative import NarrativeSource


class NarrativeDeskState(StrEnum):
    """Lifecycle of the optional retelling of one letter."""

    IDLE = "idle"
    LOADING = "loading"
    READY = "ready"
    DEGRADED = "degraded"


class NarrativeAvailability(StrEnum):
    """Whether the narrative layer is available to the desk UI."""

    DISABLED = "disabled"
    ENABLED = "enabled"
    MISCONFIGURED = "misconfigured"


@dataclass(frozen=True, slots=True)
class NarrativeStatusView:
    """Global narrative availability shown by the desk."""

    availability: NarrativeAvailability
    notice_key: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.availability, NarrativeAvailability):
            raise TypeError("narrative status availability must be a NarrativeAvailability")
        if self.notice_key is not None and (
            not isinstance(self.notice_key, str) or not self.notice_key.strip()
        ):
            raise ValueError("narrative status notice_key must be a non-empty string or None")

    @property
    def enabled(self) -> bool:
        """Return whether letter retelling controls may be shown."""
        return self.availability is NarrativeAvailability.ENABLED


@dataclass(frozen=True, slots=True)
class LetterNarrativeView:
    """One letter's narrative state, safe for presentation."""

    letter_id: str
    state: NarrativeDeskState = NarrativeDeskState.IDLE
    text: str = ""
    source: NarrativeSource | None = None
    reason_code: str | None = None
    reason_key: str | None = None
    can_request: bool = False
    can_retry: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.letter_id, str) or not self.letter_id.strip():
            raise ValueError("letter narrative view requires a non-empty letter_id")
        if not isinstance(self.state, NarrativeDeskState):
            raise TypeError("letter narrative state must be a NarrativeDeskState")
        if not isinstance(self.text, str):
            raise TypeError("letter narrative text must be a str")
        if self.source is not None and not isinstance(self.source, NarrativeSource):
            raise TypeError("letter narrative source must be a NarrativeSource or None")
        for name in ("reason_code", "reason_key"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"letter narrative {name} must be a non-empty string or None")
        if not isinstance(self.can_request, bool) or not isinstance(self.can_retry, bool):
            raise TypeError("letter narrative flags must be bool")
