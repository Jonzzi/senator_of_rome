"""Family archive entries that survive the death of their author.

An archive is deliberately not a knowledge base: it stores a reference to a
surviving record (usually a letter) without granting the successor the dead
character's beliefs or secrets.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from senator_of_rome.core._validation import require_int, require_str
from senator_of_rome.core.ids import GensId, MessageId, require_id
from senator_of_rome.core.time import Tick


class ArchiveKind(StrEnum):
    """What kind of family record is preserved."""

    LETTER = "letter"
    WILL = "will"
    RECORD = "record"


@dataclass(frozen=True, slots=True)
class ArchiveEntry:
    """One immutable record in a gens archive."""

    id: str
    gens_id: GensId
    kind: ArchiveKind
    created_tick: Tick
    title_key: str
    note_key: str
    source_message_id: MessageId | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", require_id(self.id, field="archive.id"))
        object.__setattr__(
            self,
            "gens_id",
            GensId(require_id(self.gens_id, field="archive.gens_id")),
        )
        if not isinstance(self.kind, ArchiveKind):
            raise TypeError("archive.kind must be an ArchiveKind")
        created = require_int(self.created_tick, field="archive.created_tick")
        if created < 0:
            raise ValueError("archive.created_tick must be non-negative")
        object.__setattr__(self, "created_tick", Tick(created))
        object.__setattr__(
            self, "title_key", require_str(self.title_key, field="archive.title_key")
        )
        object.__setattr__(self, "note_key", require_str(self.note_key, field="archive.note_key"))
        if self.source_message_id is not None:
            object.__setattr__(
                self,
                "source_message_id",
                MessageId(require_id(self.source_message_id, field="archive.source_message_id")),
            )
