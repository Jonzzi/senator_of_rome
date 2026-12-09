"""Save slots, repository protocol and UI-safe save errors."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from senator_of_rome.application.journal import JournalEntry
from senator_of_rome.core._validation import require_int
from senator_of_rome.domain.campaign.state import CampaignState

AUTOSAVE_SLOT_COUNT = 3


@dataclass(frozen=True, slots=True)
class SaveBundle:
    """One full save: campaign state plus the bounded command journal."""

    state: CampaignState
    journal: tuple[JournalEntry, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.state, CampaignState):
            raise TypeError("save bundle state must be a CampaignState")
        if not isinstance(self.journal, tuple):
            raise TypeError("save bundle journal must be a tuple")
        for entry in self.journal:
            if not isinstance(entry, JournalEntry):
                raise TypeError("save bundle journal must contain JournalEntry values")


class SaveError(RuntimeError):
    """Base class for save/load failures carrying a localization key."""

    code = "save_error"
    localization_key = "save.error.corrupted"

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.code)


class SaveNotFound(SaveError):
    """No save exists in the requested slot."""

    code = "save_not_found"
    localization_key = "save.error.not_found"


class SaveCorrupted(SaveError):
    """The save file is unreadable, malformed or internally inconsistent."""

    code = "save_corrupted"
    localization_key = "save.error.corrupted"


class SaveIncompatible(SaveError):
    """The save was written for different content or a different schema."""

    code = "save_incompatible"
    localization_key = "save.error.incompatible"


class SaveHashMismatch(SaveCorrupted):
    """The stored state hash does not match the stored state."""

    code = "save_hash_mismatch"
    localization_key = "save.error.hash_mismatch"


class SaveWriteFailed(SaveError):
    """The save could not be written to disk."""

    code = "save_write_failed"
    localization_key = "save.error.write_failed"


class SaveSlotKind(StrEnum):
    """Kinds of save slots known to the game."""

    AUTOSAVE = "autosave"
    QUICKSAVE = "quicksave"
    MANUAL = "manual"


@dataclass(frozen=True, slots=True)
class SaveSlot:
    """A concrete save slot.

    Autosave has three rotation slots numbered 0..2; quicksave has a single
    slot; manual saves use 1..99.
    """

    kind: SaveSlotKind
    index: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.kind, SaveSlotKind):
            raise TypeError(
                f"save slot kind must be a SaveSlotKind, got {type(self.kind).__name__}"
            )
        index = require_int(self.index, field="save_slot.index")
        if self.kind is SaveSlotKind.AUTOSAVE and not 0 <= index < AUTOSAVE_SLOT_COUNT:
            raise ValueError(f"autosave slot index must be in 0..{AUTOSAVE_SLOT_COUNT - 1}")
        if self.kind is SaveSlotKind.QUICKSAVE and index != 0:
            raise ValueError("quicksave slot index must be 0")
        if self.kind is SaveSlotKind.MANUAL and not 1 <= index <= 99:
            raise ValueError("manual slot index must be in 1..99")

    @property
    def file_name(self) -> str:
        """Stable file name for this slot."""
        if self.kind is SaveSlotKind.AUTOSAVE:
            return f"autosave_{self.index}.json"
        if self.kind is SaveSlotKind.QUICKSAVE:
            return "quicksave.json"
        return f"manual_{self.index}.json"


class SaveRepository(Protocol):
    """Persistence port used by :class:`GameSession`."""

    def save(self, bundle: SaveBundle, slot: SaveSlot) -> None: ...

    def load(self, slot: SaveSlot) -> SaveBundle: ...

    def autosave(self, bundle: SaveBundle) -> SaveSlot:
        """Write a rotating autosave and return the chosen slot."""
        ...

    def load_latest_autosave(self) -> SaveBundle:
        """Load the autosave with the highest turn, falling back deterministically."""
        ...

    def has_any_save(self) -> bool:
        """Return whether at least one save file exists in any slot."""
        ...

    def load_newest(self) -> SaveBundle:
        """Load the most recently written readable save across all slots."""
        ...
