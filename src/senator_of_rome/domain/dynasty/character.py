"""Characters, their visible identity and their hidden personality."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import CharacterId, GensId, require_id, require_loc_key
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.dynasty.birth import BirthDate


class Sex(StrEnum):
    """Biological sex used by the default agnatic succession law."""

    MALE = "male"
    FEMALE = "female"


class CharacterStatus(StrEnum):
    """Social position of a character inside the gens and the Republic.

    ``None`` is allowed only for migrated saves whose legacy content did not
    know this field. Authored content must set it explicitly.
    """

    SENATOR = "senator"
    EQUESTRIAN = "equestrian"
    WIFE = "wife"
    WIDOW = "widow"
    DAUGHTER = "daughter"
    CHILD = "child"


@dataclass(frozen=True, slots=True)
class Attributes:
    """Visible capabilities of a character.

    ``virtus``–``astutia`` use the 1..5 design scale from Book 5. ``fama`` and
    ``pietas`` use 0..100. Values are never rendered as raw numbers by the UI.
    """

    virtus: int = 3
    prudentia: int = 3
    gratia: int = 3
    astutia: int = 3
    fama: int = 50
    pietas: int = 50

    def __post_init__(self) -> None:
        for name in ("virtus", "prudentia", "gratia", "astutia"):
            value = require_int(getattr(self, name), field=f"attributes.{name}")
            if not 1 <= value <= 5:
                raise ValueError(f"attributes.{name} must be in 1..5, got {value}")
        for name in ("fama", "pietas"):
            value = require_int(getattr(self, name), field=f"attributes.{name}")
            if not 0 <= value <= 100:
                raise ValueError(f"attributes.{name} must be in 0..100, got {value}")


@dataclass(frozen=True, slots=True)
class Personality:
    """Hidden drives of a character; never rendered as raw numbers."""

    ambition: int = 50
    loyalty: int = 50
    bond: int = 50

    def __post_init__(self) -> None:
        for name in ("ambition", "loyalty", "bond"):
            value = require_int(getattr(self, name), field=f"personality.{name}")
            if not 0 <= value <= 100:
                raise ValueError(f"personality.{name} must be in 0..100, got {value}")


@dataclass(frozen=True, slots=True)
class Character:
    """One member of a gens.

    A character is a saved fact of the simulation. Names, offices and traits
    are resolved through localization by their stable IDs elsewhere; no display
    text is stored here.
    """

    id: CharacterId
    gens_id: GensId
    birth: BirthDate
    sex: Sex = Sex.MALE
    father_id: CharacterId | None = None
    mother_id: CharacterId | None = None
    legitimate: bool = True
    traits: tuple[str, ...] = ()
    personality: Personality = Personality()
    attributes: Attributes = Attributes()
    status: CharacterStatus | None = None
    head_of_gens: bool = False
    office: str | None = None
    former_offices: tuple[str, ...] = ()
    epithets: tuple[str, ...] = ()
    natal_gens_id: GensId | None = None
    spouse_id: CharacterId | None = None
    alive: bool = True
    death_tick: Tick | None = None
    name_key: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", CharacterId(require_id(self.id, field="character.id")))
        object.__setattr__(
            self,
            "gens_id",
            GensId(require_id(self.gens_id, field="character.gens_id")),
        )
        if not isinstance(self.birth, BirthDate):
            raise TypeError("character.birth must be a BirthDate")
        if self.name_key is not None:
            object.__setattr__(
                self,
                "name_key",
                require_loc_key(self.name_key, field="character.name_key"),
            )
        if not isinstance(self.sex, Sex):
            raise TypeError("character.sex must be a Sex")
        if not isinstance(self.personality, Personality):
            raise TypeError("character.personality must be a Personality")
        if not isinstance(self.attributes, Attributes):
            raise TypeError("character.attributes must be an Attributes")
        if self.status is not None and not isinstance(self.status, CharacterStatus):
            raise TypeError("character.status must be a CharacterStatus or None")
        if (
            self.status in (CharacterStatus.WIFE, CharacterStatus.WIDOW, CharacterStatus.DAUGHTER)
            and self.sex is not Sex.FEMALE
        ):
            raise ValueError("wife, widow and daughter statuses require a female character")
        if self.status in (CharacterStatus.SENATOR, CharacterStatus.EQUESTRIAN) and (
            self.sex is not Sex.MALE
        ):
            raise ValueError("senator and equestrian statuses require a male character")
        for name in ("father_id", "mother_id", "spouse_id"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(
                    self,
                    name,
                    CharacterId(require_id(value, field=f"character.{name}")),
                )
        if self.natal_gens_id is not None:
            object.__setattr__(
                self,
                "natal_gens_id",
                GensId(require_id(self.natal_gens_id, field="character.natal_gens_id")),
            )
        if self.father_id == self.id or self.mother_id == self.id:
            raise ValueError("a character cannot be their own parent")
        if self.spouse_id == self.id:
            raise ValueError("a character cannot be their own spouse")
        if not isinstance(self.legitimate, bool):
            raise TypeError("character.legitimate must be a bool")
        if not isinstance(self.head_of_gens, bool):
            raise TypeError("character.head_of_gens must be a bool")
        traits = tuple(sorted(set(self.traits)))
        for trait in traits:
            require_id(trait, field="character.traits")
        object.__setattr__(self, "traits", traits)
        if self.office is not None:
            object.__setattr__(
                self,
                "office",
                require_id(self.office, field="character.office"),
            )
        former = tuple(sorted(set(self.former_offices)))
        for office in former:
            require_id(office, field="character.former_offices")
        object.__setattr__(self, "former_offices", former)
        epithets = tuple(sorted(set(self.epithets)))
        for epithet in epithets:
            require_id(epithet, field="character.epithets")
        object.__setattr__(self, "epithets", epithets)
        if not isinstance(self.alive, bool):
            raise TypeError("character.alive must be a bool")
        if self.death_tick is not None:
            death = require_int(self.death_tick, field="character.death_tick")
            if death < 0:
                raise ValueError("character.death_tick must be non-negative")
            if self.alive:
                raise ValueError("a character with a death tick must not be alive")
            object.__setattr__(self, "death_tick", Tick(death))

    @property
    def is_male(self) -> bool:
        """Return whether the character is male under the default law."""
        return self.sex is Sex.MALE

    def age_at(self, historical_year: int) -> int:
        """Return completed age at a historical year."""
        return self.birth.age_at(historical_year)
