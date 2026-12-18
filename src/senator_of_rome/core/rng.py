"""Deterministic named random streams.

Every random decision must use an explicitly named stream. A stream seed is
derived from the campaign seed, the stream name and an optional decision
context, so adding a new decision never shifts existing rolls.
"""

from __future__ import annotations

import hashlib
import random
from collections.abc import Iterable, Mapping
from typing import TypedDict

from senator_of_rome.core._validation import require_int, require_str

_RANDOM_STATE_VERSION = 3


class RngStreamState(TypedDict):
    """JSON-ready snapshot of one named random stream."""

    name: str
    context: str
    version: int
    state: list[int]
    gauss_next: str | None


def _require_stream_name(value: object, *, field: str = "name") -> str:
    name = require_str(value, field=field)
    if any(character.isspace() for character in name):
        raise ValueError(f"{field} must not contain whitespace")
    return name


def derive_stream_seed(campaign_seed: int, stream: str, context: str = "") -> int:
    """Derive a 64-bit stream seed from the campaign seed and stream identity.

    The first eight bytes of the BLAKE2b digest are interpreted as a big-endian
    unsigned integer.
    """
    seed = require_int(campaign_seed, field="campaign_seed")
    if seed < 0:
        raise ValueError(f"campaign_seed must be non-negative, got {seed}")
    name = _require_stream_name(stream, field="stream")
    suffix = require_str(context, field="context", allow_empty=True)
    material = f"{seed}:{name}:{suffix}".encode()
    digest = hashlib.blake2b(material, digest_size=8).digest()
    return int.from_bytes(digest, byteorder="big", signed=False)


class RngService:
    """Lazily created, independently seeded random streams.

    Use :meth:`snapshot` to embed the streams in campaign state and
    :meth:`restore` after loading a save.
    """

    __slots__ = ("_campaign_seed", "_streams")

    def __init__(self, campaign_seed: int) -> None:
        seed = require_int(campaign_seed, field="campaign_seed")
        if seed < 0:
            raise ValueError(f"campaign_seed must be non-negative, got {seed}")
        self._campaign_seed = seed
        self._streams: dict[tuple[str, str], random.Random] = {}

    @property
    def campaign_seed(self) -> int:
        """Seed this service derives all stream seeds from."""
        return self._campaign_seed

    def stream(self, name: str, context: str = "") -> random.Random:
        """Return the named stream, creating it on first use.

        The pair ``(name, context)`` identifies a stream. Reusing the same pair
        continues the same sequence; a different context starts a new one.
        """
        stream_name = _require_stream_name(name, field="name")
        stream_context = require_str(context, field="context", allow_empty=True)
        key = (stream_name, stream_context)
        existing = self._streams.get(key)
        if existing is not None:
            return existing
        created = random.Random(
            derive_stream_seed(self._campaign_seed, stream_name, stream_context)
        )
        self._streams[key] = created
        return created

    def derived(self, name: str, context: str = "") -> random.Random:
        """Return a fresh stream seeded from ``name`` and ``context``.

        Unlike :meth:`stream`, a derived stream is not stored in the snapshot.
        Use it for one-shot or context-isolated rolls (for example, an annual
        check with the year in the context) so campaign state does not grow
        with every entity ever simulated.
        """
        stream_name = _require_stream_name(name, field="name")
        stream_context = require_str(context, field="context", allow_empty=True)
        return random.Random(derive_stream_seed(self._campaign_seed, stream_name, stream_context))

    def snapshot(self) -> list[RngStreamState]:
        """Return a sorted JSON-ready snapshot of all active streams."""
        records: list[RngStreamState] = []
        for (name, context), stream in sorted(self._streams.items()):
            version, internal_state, gauss_next = stream.getstate()
            records.append(
                RngStreamState(
                    name=name,
                    context=context,
                    version=version,
                    state=list(internal_state),
                    gauss_next=None if gauss_next is None else gauss_next.hex(),
                )
            )
        return records

    def restore(self, records: Iterable[Mapping[str, object]]) -> None:
        """Replace all active streams with a previously saved snapshot."""
        restored: dict[tuple[str, str], random.Random] = {}
        for record in records:
            name = _require_stream_name(record.get("name"), field="name")
            context = require_str(record.get("context"), field="context", allow_empty=True)
            version = require_int(record.get("version"), field="version")
            if version != _RANDOM_STATE_VERSION:
                raise ValueError(f"unsupported random state version: {version}")

            raw_state = record.get("state")
            if not isinstance(raw_state, list):
                raise TypeError("state must be a list of integers")
            internal_state = tuple(
                require_int(value, field=f"state[{index}]") for index, value in enumerate(raw_state)
            )

            raw_gauss = record.get("gauss_next")
            if raw_gauss is None:
                gauss_next: float | None = None
            elif isinstance(raw_gauss, str):
                try:
                    gauss_next = float.fromhex(raw_gauss)
                except ValueError as error:
                    raise ValueError("gauss_next must be a hexadecimal float") from error
            else:
                raise TypeError("gauss_next must be a str or None")

            key = (name, context)
            if key in restored:
                raise ValueError(f"duplicate random stream: {name!r} with context {context!r}")
            stream = random.Random(0)  # deterministic placeholder; state is replaced below
            try:
                stream.setstate((version, internal_state, gauss_next))
            except (TypeError, ValueError) as error:
                raise ValueError(f"invalid random state for stream {name!r}") from error
            restored[key] = stream
        self._streams = restored
