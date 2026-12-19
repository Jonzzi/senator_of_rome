"""Narrative response caches kept outside campaign saves and state hashes."""

from __future__ import annotations

import contextlib
import json
import logging
import os
import tempfile
import threading
from collections import OrderedDict
from collections.abc import Mapping
from pathlib import Path

from pydantic import ValidationError

from senator_of_rome.application.ports.narrative import (
    NarrativeCache,
    NarrativeResponse,
)
from senator_of_rome.infrastructure.narrative.schema import NarrativeResponsePayload
from senator_of_rome.infrastructure.persistence.paths import default_save_dir

logger = logging.getLogger(__name__)

CACHE_FORMAT = 1
CACHE_FILE_NAME = "narrative.json"


def default_narrative_cache_path(
    *,
    env: Mapping[str, str] | None = None,
    platform: str | None = None,
) -> Path:
    """Return the per-user narrative cache file next to the save directory."""
    return default_save_dir(env=env, platform=platform).parent / "cache" / CACHE_FILE_NAME


class NullNarrativeCache:
    """Cache implementation used when caching is disabled."""

    def get(self, key: str) -> NarrativeResponse | None:
        return None

    def put(self, key: str, response: NarrativeResponse) -> None:
        return None


class MemoryNarrativeCache:
    """Thread-safe bounded LRU cache for one process."""

    def __init__(self, max_entries: int = 256) -> None:
        if isinstance(max_entries, bool) or not isinstance(max_entries, int):
            raise TypeError("cache max_entries must be an int")
        if max_entries < 1:
            raise ValueError("cache max_entries must be positive")
        self._max_entries = max_entries
        self._entries: OrderedDict[str, NarrativeResponse] = OrderedDict()
        self._lock = threading.RLock()

    def get(self, key: str) -> NarrativeResponse | None:
        with self._lock:
            response = self._entries.pop(key, None)
            if response is None:
                return None
            self._entries[key] = response
            return response

    def put(self, key: str, response: NarrativeResponse) -> None:
        if not isinstance(response, NarrativeResponse):
            raise TypeError("cache response must be a NarrativeResponse")
        with self._lock:
            self._entries.pop(key, None)
            self._entries[key] = response
            self._trim_locked()

    def _trim_locked(self) -> None:
        while len(self._entries) > self._max_entries:
            self._entries.popitem(last=False)


class JsonNarrativeCache:
    """Persistent LRU cache with graceful corruption and I/O degradation.

    The file contains only validated response text and classifications. Prompt
    text, claim bodies and API keys are never written to it.
    """

    def __init__(self, path: Path, *, max_entries: int = 256) -> None:
        if isinstance(max_entries, bool) or not isinstance(max_entries, int):
            raise TypeError("cache max_entries must be an int")
        if max_entries < 1:
            raise ValueError("cache max_entries must be positive")
        self._path = Path(path)
        self._max_entries = max_entries
        self._entries: OrderedDict[str, NarrativeResponse] = OrderedDict()
        self._lock = threading.RLock()
        self._loaded = False

    def get(self, key: str) -> NarrativeResponse | None:
        with self._lock:
            self._load_locked()
            response = self._entries.pop(key, None)
            if response is None:
                return None
            self._entries[key] = response
            return response

    def put(self, key: str, response: NarrativeResponse) -> None:
        if not isinstance(response, NarrativeResponse):
            raise TypeError("cache response must be a NarrativeResponse")
        with self._lock:
            self._load_locked()
            self._entries.pop(key, None)
            self._entries[key] = response
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)
            self._write_locked()

    def _load_locked(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        if not self._path.is_file():
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("ignoring unreadable narrative cache %s: %s", self._path, exc)
            return
        if not isinstance(raw, dict) or raw.get("format") != CACHE_FORMAT:
            logger.warning("ignoring incompatible narrative cache %s", self._path)
            return
        entries = raw.get("entries")
        if not isinstance(entries, dict):
            logger.warning("ignoring malformed narrative cache %s", self._path)
            return
        for key, value in entries.items():
            if not isinstance(key, str) or not key:
                continue
            if not isinstance(value, dict):
                continue
            try:
                response = NarrativeResponsePayload.model_validate(value).to_response()
            except (ValidationError, TypeError, ValueError):
                continue
            self._entries[key] = response
        while len(self._entries) > self._max_entries:
            self._entries.popitem(last=False)

    def _write_locked(self) -> None:
        payload = {
            "format": CACHE_FORMAT,
            "entries": {
                key: NarrativeResponsePayload.from_response(response).model_dump(mode="json")
                for key, response in self._entries.items()
            },
        }
        temp_path: Path | None = None
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self._path.parent,
                prefix=f".{self._path.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temp_path = Path(handle.name)
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, self._path)
        except OSError as exc:
            logger.warning("cannot write narrative cache %s: %s", self._path, exc)
            if temp_path is not None:
                with contextlib.suppress(OSError):
                    temp_path.unlink(missing_ok=True)


def build_narrative_cache(
    *,
    enabled: bool,
    path: Path | None,
    max_entries: int,
) -> NarrativeCache:
    """Create a persistent or null cache from validated config values."""
    if not enabled:
        return NullNarrativeCache()
    return JsonNarrativeCache(path or default_narrative_cache_path(), max_entries=max_entries)
