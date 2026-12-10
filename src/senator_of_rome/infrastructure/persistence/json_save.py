"""Atomic JSON save repository with autosave rotation and integrity checks."""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from senator_of_rome import __version__
from senator_of_rome.application.journal import JournalEntry
from senator_of_rome.application.ports.saves import (
    AUTOSAVE_SLOT_COUNT,
    SaveBundle,
    SaveCorrupted,
    SaveHashMismatch,
    SaveIncompatible,
    SaveNotFound,
    SaveSlot,
    SaveSlotKind,
    SaveWriteFailed,
)
from senator_of_rome.core.serialization import state_hash
from senator_of_rome.core.time import CampaignCalendar
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.infrastructure.persistence.envelope import (
    SAVE_FORMAT,
    SaveDate,
    SaveEnvelope,
)
from senator_of_rome.infrastructure.persistence.migrations import (
    MigrationError,
    can_migrate,
    migrate_state,
    verify_legacy_hash,
)
from senator_of_rome.infrastructure.persistence.paths import SavePaths
from senator_of_rome.infrastructure.persistence.state_codec import (
    StateDecodeError,
    decode_state,
    encode_state,
)

NowT = Callable[[], datetime]


def _utc_now() -> datetime:
    return datetime.now(UTC)


class JsonSaveRepository:
    """JSON save files implementing :class:`SaveRepository`.

    The repository owns only persistence concerns. It validates the envelope,
    rebuilds domain objects, mirrors identity fields and verifies the canonical
    state hash before returning a save.
    """

    def __init__(
        self,
        root: Path | SavePaths,
        *,
        content_version: str,
        schema_version: int,
        calendar: CampaignCalendar,
        now: NowT | None = None,
    ) -> None:
        self._paths = root if isinstance(root, SavePaths) else SavePaths(Path(root))
        self._content_version = content_version
        self._schema_version = schema_version
        self._calendar = calendar
        self._now: NowT = _utc_now if now is None else now

    @property
    def paths(self) -> SavePaths:
        """Filesystem layout used by this repository."""
        return self._paths

    def save(self, bundle: SaveBundle, slot: SaveSlot) -> None:
        """Write ``bundle`` to ``slot`` atomically."""
        envelope = self._make_envelope(bundle)
        payload = envelope.model_dump(mode="json")
        path = self._paths.path_for(slot)
        try:
            _atomic_write_json(path, payload)
        except OSError as exc:
            raise SaveWriteFailed(f"cannot write save {path}: {exc}") from exc

    def load(self, slot: SaveSlot) -> SaveBundle:
        """Read, validate and rebuild a campaign bundle."""
        path = self._paths.path_for(slot)
        if not path.is_file():
            raise SaveNotFound(f"save file does not exist: {path}")

        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise SaveCorrupted(f"cannot read save {path}: {exc}") from exc
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as exc:
            raise SaveCorrupted(f"save {path} is not valid JSON: {exc}") from exc
        try:
            envelope = SaveEnvelope.model_validate(raw)
        except ValidationError as exc:
            raise SaveCorrupted(f"save {path} has an invalid envelope: {exc}") from exc

        self._require_compatible(envelope, path)

        migrated = envelope.schema_version != self._schema_version
        if migrated:
            try:
                verify_legacy_hash(
                    envelope.state,
                    envelope.state_hash,
                    from_schema=envelope.schema_version,
                )
            except MigrationError as exc:
                raise SaveHashMismatch(f"save {path}: {exc}") from exc
            try:
                payload = migrate_state(
                    envelope.state,
                    from_schema=envelope.schema_version,
                    to_schema=self._schema_version,
                )
            except MigrationError as exc:
                raise SaveIncompatible(f"save {path} cannot be migrated: {exc}") from exc
        else:
            payload = envelope.state

        try:
            state = decode_state(payload)
        except StateDecodeError as exc:
            raise SaveCorrupted(f"save {path} has invalid state: {exc}") from exc
        except (TypeError, ValueError) as exc:
            raise SaveCorrupted(f"save {path} has invalid state: {exc}") from exc

        self._check_mirror(envelope, state, path)
        if not migrated:
            actual_hash = state_hash(state)
            if actual_hash != envelope.state_hash:
                raise SaveHashMismatch(
                    f"save {path} state hash mismatch: stored {envelope.state_hash}, "
                    f"actual {actual_hash}"
                )
        try:
            journal = tuple(
                JournalEntry.from_dict(record, field=f"journal[{index}]")
                for index, record in enumerate(envelope.journal)
            )
        except (TypeError, ValueError) as exc:
            raise SaveCorrupted(f"save {path} has invalid journal: {exc}") from exc
        return SaveBundle(state=state, journal=journal)

    def autosave(self, bundle: SaveBundle) -> SaveSlot:
        """Write a rotating autosave, replacing the oldest turn when full."""
        slots = tuple(
            SaveSlot(SaveSlotKind.AUTOSAVE, index) for index in range(AUTOSAVE_SLOT_COUNT)
        )
        candidates: list[tuple[int, int, SaveSlot]] = []
        for slot in slots:
            path = self._paths.path_for(slot)
            if not path.exists():
                self.save(bundle, slot)
                return slot
            envelope = self._peek(slot)
            turn = -1 if envelope is None else envelope.turn
            candidates.append((turn, slot.index, slot))

        _, _, oldest = min(candidates)
        self.save(bundle, oldest)
        return oldest

    def load_latest_autosave(self) -> SaveBundle:
        """Load the autosave with the highest turn; ties prefer higher index."""
        candidates: list[tuple[int, int, SaveSlot]] = []
        for index in range(AUTOSAVE_SLOT_COUNT):
            slot = SaveSlot(SaveSlotKind.AUTOSAVE, index)
            envelope = self._peek(slot)
            if envelope is not None:
                candidates.append((envelope.turn, index, slot))
        if not candidates:
            raise SaveNotFound("no autosave slots exist")

        first_error: SaveCorrupted | SaveIncompatible | None = None
        for _, _, slot in sorted(candidates, reverse=True):
            try:
                return self.load(slot)
            except (SaveCorrupted, SaveIncompatible) as exc:
                if first_error is None:
                    first_error = exc
        if first_error is not None:
            raise first_error
        raise SaveNotFound("no readable autosave slots exist")

    def has_any_save(self) -> bool:
        """Return whether any quicksave, autosave or manual save exists."""
        return any(self._paths.path_for(slot).is_file() for slot in self._all_slots())

    def load_newest(self) -> SaveBundle:
        """Load the most recently written readable save across all slots.

        ``saved_at`` is the primary key because it reflects the last write, even
        when an older campaign has advanced further. Turn and slot order are
        deterministic tie-breakers. Unreadable files are skipped; if no readable
        candidates remain, the first corruption is reported.
        """
        candidates: list[tuple[datetime, int, int, SaveSlot]] = []
        unreadable: list[SaveCorrupted] = []
        for order, slot in enumerate(self._all_slots()):
            path = self._paths.path_for(slot)
            if not path.is_file():
                continue
            envelope = self._peek(slot)
            if envelope is None:
                unreadable.append(SaveCorrupted(f"save {path} is unreadable"))
                continue
            saved_at = envelope.saved_at
            if saved_at.tzinfo is None:
                saved_at = saved_at.replace(tzinfo=UTC)
            candidates.append((saved_at, envelope.turn, -order, slot))

        if not candidates:
            if unreadable:
                raise unreadable[0]
            raise SaveNotFound("no save slots exist")

        first_error: SaveCorrupted | SaveIncompatible | None = None
        for _, _, _, slot in sorted(candidates, key=lambda item: item[:3], reverse=True):
            try:
                return self.load(slot)
            except (SaveCorrupted, SaveIncompatible) as exc:
                if first_error is None:
                    first_error = exc
        if first_error is not None:
            raise first_error
        raise SaveNotFound("no readable save slots exist")

    @staticmethod
    def _all_slots() -> tuple[SaveSlot, ...]:
        slots = [SaveSlot(SaveSlotKind.QUICKSAVE)]
        slots.extend(SaveSlot(SaveSlotKind.AUTOSAVE, index) for index in range(AUTOSAVE_SLOT_COUNT))
        slots.extend(SaveSlot(SaveSlotKind.MANUAL, index) for index in range(1, 100))
        return tuple(slots)

    def _make_envelope(self, bundle: SaveBundle) -> SaveEnvelope:
        state = bundle.state
        if state.meta.content_version != self._content_version:
            raise SaveIncompatible(
                f"state content_version {state.meta.content_version!r} does not match "
                f"current content_version {self._content_version!r}"
            )
        if state.meta.schema_version != self._schema_version:
            raise SaveIncompatible(
                f"state schema_version {state.meta.schema_version} does not match "
                f"current schema_version {self._schema_version}"
            )
        date = self._calendar.to_date(state.tick)
        return SaveEnvelope(
            format=SAVE_FORMAT,
            schema_version=self._schema_version,
            content_version=self._content_version,
            game_version=__version__,
            campaign_id=state.meta.campaign_id,
            campaign_seed=state.meta.campaign_seed,
            turn=state.turn.index,
            date=SaveDate(
                historical_year=date.historical_year,
                month=date.month,
                half=date.half,
            ),
            state_hash=state_hash(state),
            saved_at=self._now(),
            state=encode_state(state),
            journal=tuple(entry.to_dict() for entry in bundle.journal),
        )

    def _peek(self, slot: SaveSlot) -> SaveEnvelope | None:
        path = self._paths.path_for(slot)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            return SaveEnvelope.model_validate(raw)
        except (OSError, json.JSONDecodeError, ValidationError):
            return None

    def _require_compatible(self, envelope: SaveEnvelope, path: Path) -> None:
        if envelope.content_version != self._content_version:
            raise SaveIncompatible(
                f"save {path} content_version {envelope.content_version!r} does not match "
                f"current content_version {self._content_version!r}"
            )
        if envelope.schema_version != self._schema_version and not can_migrate(
            envelope.schema_version,
            self._schema_version,
        ):
            raise SaveIncompatible(
                f"save {path} schema_version {envelope.schema_version} cannot be "
                f"migrated to {self._schema_version}"
            )

    def _check_mirror(
        self,
        envelope: SaveEnvelope,
        state: CampaignState,
        path: Path,
    ) -> None:
        if envelope.campaign_id != state.meta.campaign_id:
            raise SaveCorrupted(f"save {path} campaign_id does not match its state")
        if envelope.campaign_seed != state.meta.campaign_seed:
            raise SaveCorrupted(f"save {path} campaign_seed does not match its state")
        if envelope.turn != state.turn.index:
            raise SaveCorrupted(f"save {path} turn does not match its state")
        if state.meta.content_version != self._content_version:
            raise SaveIncompatible(f"save {path} state content_version does not match content")
        if state.meta.schema_version != self._schema_version:
            raise SaveIncompatible(f"save {path} state schema_version does not match content")
        try:
            date = self._calendar.to_date(state.tick)
        except ValueError as exc:
            raise SaveCorrupted(f"save {path} tick is outside the campaign: {exc}") from exc
        expected = SaveDate(
            historical_year=date.historical_year,
            month=date.month,
            half=date.half,
        )
        if envelope.date != expected:
            raise SaveCorrupted(f"save {path} date does not match its tick")


def _atomic_write_json(path: Path, payload: object) -> None:
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
