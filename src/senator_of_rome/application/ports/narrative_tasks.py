"""Port for running narrative requests outside the UI thread."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from senator_of_rome.application.narrative_service import NarrativeResult
from senator_of_rome.core._validation import require_int, require_str


@dataclass(frozen=True, slots=True)
class NarrativeTaskOutcome:
    """A completed background narrative task."""

    key: str
    generation: int
    result: NarrativeResult | None = None
    error: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "key", require_str(self.key, field="narrative.task.key"))
        generation = require_int(self.generation, field="narrative.task.generation")
        if generation < 0:
            raise ValueError("narrative.task.generation must be non-negative")
        object.__setattr__(self, "generation", generation)
        if (self.result is None) == (self.error is None):
            raise ValueError("narrative task outcome requires exactly one of result or error")
        if self.error is not None and (not isinstance(self.error, str) or not self.error.strip()):
            raise ValueError("narrative task error must be a non-empty string")


class NarrativeTaskRunner(Protocol):
    """Queue and poll background narrative work without blocking the caller."""

    def submit(
        self,
        *,
        key: str,
        generation: int,
        run: Callable[[], NarrativeResult],
    ) -> None: ...

    def poll(self) -> tuple[NarrativeTaskOutcome, ...]: ...

    def cancel_pending(self) -> None: ...

    def close(self) -> None: ...
