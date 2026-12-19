"""Narrative port and its knowledge-safe request/response contracts.

The narrative layer may rewrite text for atmosphere, but it never mutates
campaign state. Requests contain only claims already visible to the player or
known to an NPC, localized context and the template fallback. Objective facts,
hidden secrets and raw domain values stay inside the simulation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import require_id

NARRATIVE_SCHEMA_VERSION = 1
DEFAULT_MAX_CHARS = 1200
MAX_RESPONSE_CHARS = 4000


class NarrativeScene(StrEnum):
    """Kinds of narrative moments supported by the port."""

    LETTER = "letter"
    DIALOGUE = "dialogue"


class NarrativeTone(StrEnum):
    """Closed tone vocabulary accepted from a narrator."""

    NEUTRAL = "neutral"
    FORMAL = "formal"
    WARM = "warm"
    COLD = "cold"
    ANXIOUS = "anxious"
    THREATENING = "threatening"


class NarrativePromise(StrEnum):
    """Closed vocabulary of intentions a narrator may signal.

    Applying a promise to the simulation is a separate, validated domain
    operation; the narrative layer only classifies the text.
    """

    SUPPORT = "support"
    MEETING = "meeting"
    PAYMENT = "payment"
    FAVOR = "favor"


class NarrativeSource(StrEnum):
    """Where the text shown to the player came from."""

    TEMPLATE = "template"
    LLM = "llm"


class NarrativeFailure(RuntimeError):
    """A provider failure that must degrade to the template narrator."""

    def __init__(self, code: str, message: str | None = None) -> None:
        self.code = require_id(code, field="narrative.failure.code")
        super().__init__(message or self.code)


class NarrativeValidationError(NarrativeFailure):
    """A narrative response violates its request contract."""

    def __init__(self, message: str) -> None:
        super().__init__("invalid_response", message)


@dataclass(frozen=True, slots=True)
class NarrativeClaim:
    """One already-perceived claim exposed to the narrator."""

    id: str
    text: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", require_id(self.id, field="narrative.claim.id"))
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("narrative.claim.text must be a non-empty string")
        object.__setattr__(self, "text", self.text.strip())


@dataclass(frozen=True, slots=True)
class NarrativeNpcCard:
    """Player-safe description of the NPC whose voice is requested."""

    id: str
    name: str
    role: str = ""
    attitude: str = ""
    traits: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", require_id(self.id, field="narrative.npc.id"))
        for name in ("name", "role", "attitude"):
            value = getattr(self, name)
            if not isinstance(value, str):
                raise TypeError(f"narrative.npc.{name} must be a str")
        if not self.name.strip():
            raise ValueError("narrative.npc.name must not be empty")
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "role", self.role.strip())
        object.__setattr__(self, "attitude", self.attitude.strip())
        traits = tuple(self.traits)
        for trait in traits:
            if not isinstance(trait, str) or not trait.strip():
                raise ValueError("narrative.npc.traits must contain non-empty strings")
        object.__setattr__(self, "traits", tuple(sorted({trait.strip() for trait in traits})))


@dataclass(frozen=True, slots=True)
class NarrativeConstraints:
    """Presentation limits for one narrative response."""

    language: str = "ru"
    max_chars: int = DEFAULT_MAX_CHARS
    tone: NarrativeTone = NarrativeTone.NEUTRAL

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "language",
            require_id(self.language, field="narrative.constraints.language"),
        )
        max_chars = require_int(self.max_chars, field="narrative.constraints.max_chars")
        if not 1 <= max_chars <= MAX_RESPONSE_CHARS:
            raise ValueError(f"narrative.constraints.max_chars must be in 1..{MAX_RESPONSE_CHARS}")
        object.__setattr__(self, "max_chars", max_chars)
        if not isinstance(self.tone, NarrativeTone):
            raise TypeError("narrative.constraints.tone must be a NarrativeTone")


@dataclass(frozen=True, slots=True)
class NarrativeResponse:
    """Validated narrative output.

    The response carries text and classification only. It cannot add facts,
    change numbers or apply promises; those are separate domain operations.
    """

    text: str
    tone: NarrativeTone = NarrativeTone.NEUTRAL
    used_claim_ids: tuple[str, ...] = ()
    disclosures: tuple[str, ...] = ()
    promises: tuple[NarrativePromise, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("narrative.response.text must be a non-empty string")
        object.__setattr__(self, "text", self.text.strip())
        if not isinstance(self.tone, NarrativeTone):
            raise TypeError("narrative.response.tone must be a NarrativeTone")
        for name in ("used_claim_ids", "disclosures"):
            values = tuple(getattr(self, name))
            seen: set[str] = set()
            normalized: list[str] = []
            for value in values:
                identifier = require_id(value, field=f"narrative.response.{name}")
                if identifier in seen:
                    raise ValueError(f"narrative.response.{name} must be unique")
                seen.add(identifier)
                normalized.append(identifier)
            object.__setattr__(self, name, tuple(normalized))
        promises = tuple(self.promises)
        seen_promises: set[NarrativePromise] = set()
        for promise in promises:
            if not isinstance(promise, NarrativePromise):
                raise TypeError("narrative.response.promises must contain NarrativePromise values")
            if promise in seen_promises:
                raise ValueError("narrative.response.promises must be unique")
            seen_promises.add(promise)
        object.__setattr__(self, "promises", promises)


@dataclass(frozen=True, slots=True)
class NarrativeRequest:
    """Everything a narrator is allowed to see for one scene."""

    scene: NarrativeScene
    fallback_text: str
    claims: tuple[NarrativeClaim, ...] = ()
    npc: NarrativeNpcCard | None = None
    scene_context: tuple[str, ...] = ()
    allowed_disclosures: tuple[str, ...] = ()
    constraints: NarrativeConstraints = field(default_factory=NarrativeConstraints)

    def __post_init__(self) -> None:
        if not isinstance(self.scene, NarrativeScene):
            raise TypeError("narrative.request.scene must be a NarrativeScene")
        if not isinstance(self.fallback_text, str) or not self.fallback_text.strip():
            raise ValueError("narrative.request.fallback_text must be a non-empty string")
        object.__setattr__(self, "fallback_text", self.fallback_text.strip())

        claims = tuple(self.claims)
        seen_claims: set[str] = set()
        for claim in claims:
            if not isinstance(claim, NarrativeClaim):
                raise TypeError("narrative.request.claims must contain NarrativeClaim values")
            if claim.id in seen_claims:
                raise ValueError("narrative.request.claims must have unique ids")
            seen_claims.add(claim.id)
        object.__setattr__(self, "claims", claims)

        if self.npc is not None and not isinstance(self.npc, NarrativeNpcCard):
            raise TypeError("narrative.request.npc must be a NarrativeNpcCard or None")

        context = tuple(self.scene_context)
        for entry in context:
            if not isinstance(entry, str) or not entry.strip():
                raise ValueError("narrative.request.scene_context must contain non-empty strings")
        object.__setattr__(self, "scene_context", tuple(entry.strip() for entry in context))

        disclosures = tuple(self.allowed_disclosures)
        seen_disclosures: set[str] = set()
        normalized_disclosures: list[str] = []
        for disclosure in disclosures:
            identifier = require_id(disclosure, field="narrative.request.allowed_disclosures")
            if identifier in seen_disclosures:
                raise ValueError("narrative.request.allowed_disclosures must be unique")
            seen_disclosures.add(identifier)
            normalized_disclosures.append(identifier)
        object.__setattr__(self, "allowed_disclosures", tuple(normalized_disclosures))

        if not isinstance(self.constraints, NarrativeConstraints):
            raise TypeError("narrative.request.constraints must be NarrativeConstraints")

    @property
    def allowed_claim_ids(self) -> tuple[str, ...]:
        """Claim ids the narrator may cite."""
        return tuple(claim.id for claim in self.claims)

    def validate_response(self, response: NarrativeResponse) -> None:
        """Reject a response that escapes the request's knowledge boundary."""
        if not isinstance(response, NarrativeResponse):
            raise TypeError("narrative response must be a NarrativeResponse")
        if len(response.text) > self.constraints.max_chars:
            raise NarrativeValidationError("narrative.response.text exceeds constraints.max_chars")
        allowed_claims = set(self.allowed_claim_ids)
        unknown_claims = sorted(set(response.used_claim_ids) - allowed_claims)
        if unknown_claims:
            raise NarrativeValidationError(
                f"narrative.response.used_claim_ids contains unknown claims: {unknown_claims}"
            )
        allowed_disclosures = set(self.allowed_disclosures)
        unknown_disclosures = sorted(set(response.disclosures) - allowed_disclosures)
        if unknown_disclosures:
            raise NarrativeValidationError(
                f"narrative.response.disclosures contains unknown entries: {unknown_disclosures}"
            )


class NarrativeCache(Protocol):
    """Optional cache for validated narrative responses."""

    def get(self, key: str) -> NarrativeResponse | None: ...

    def put(self, key: str, response: NarrativeResponse) -> None: ...


class NarrativePort(Protocol):
    """The only interface through which narrative text is produced."""

    def narrate(self, request: NarrativeRequest) -> NarrativeResponse: ...
