"""A Roman gens and its succession law."""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.core.ids import GensId, require_id


@dataclass(frozen=True, slots=True)
class Gens:
    """A family whose members share a name and inheritance rules.

    ``succession_law`` is a content law ID. The dynasty domain only understands
    the rules implemented for that law; unknown laws are rejected by content
    validation rather than silently falling back.
    """

    id: GensId
    succession_law: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", GensId(require_id(self.id, field="gens.id")))
        object.__setattr__(
            self,
            "succession_law",
            require_id(self.succession_law, field="gens.succession_law"),
        )
