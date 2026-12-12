"""Saved dynasty state: gens, characters, wills and rivalries."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import CharacterId, require_id
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.dynasty.character import Character
from senator_of_rome.domain.dynasty.gens import Gens
from senator_of_rome.domain.dynasty.rivalry import Rivalry
from senator_of_rome.domain.dynasty.will import Will


@dataclass(slots=True)
class DynastyState:
    """The player's gens and every character known to the campaign.

    ``active_character_id`` is the currently played person. It is also the actor
    ID used by knowledge, messages and commands, so no other layer needs a
    separate ``player`` concept.
    """

    active_character_id: CharacterId
    gens: dict[str, Gens]
    characters: dict[str, Character]
    wills: dict[str, Will] = field(default_factory=dict)
    rivalries: dict[str, Rivalry] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.active_character_id = CharacterId(
            require_id(self.active_character_id, field="dynasty.active_character_id")
        )
        self.gens = self._normalize_gens(self.gens)
        self.characters = self._normalize_characters(self.characters)
        self.wills = self._normalize_wills(self.wills)
        self.rivalries = self._normalize_rivalries(self.rivalries)
        if self.active_character_id not in self.characters:
            raise ValueError(f"active character {self.active_character_id!r} is not in the dynasty")
        for character in self.characters.values():
            if character.gens_id not in self.gens:
                raise ValueError(
                    f"character {character.id!r} belongs to unknown gens {character.gens_id!r}"
                )
            for parent_id in (character.father_id, character.mother_id):
                if parent_id is not None and parent_id not in self.characters:
                    raise ValueError(
                        f"character {character.id!r} references unknown parent {parent_id!r}"
                    )
        for will in self.wills.values():
            if will.testator_id not in self.characters:
                raise ValueError(f"will {will.id!r} references unknown testator")
            if will.heir_id not in self.characters:
                raise ValueError(f"will {will.id!r} references unknown heir")
        for rivalry in self.rivalries.values():
            if rivalry.character_id not in self.characters:
                raise ValueError(f"rivalry {rivalry.id!r} references unknown character")
            if rivalry.against_id not in self.characters:
                raise ValueError(f"rivalry {rivalry.id!r} references unknown target")

    @staticmethod
    def _normalize_gens(value: Mapping[str, Gens]) -> dict[str, Gens]:
        if not isinstance(value, Mapping):
            raise TypeError("dynasty.gens must be a mapping")
        result: dict[str, Gens] = {}
        for gens_id, gens in value.items():
            require_id(gens_id, field="dynasty.gens.key")
            if not isinstance(gens, Gens):
                raise TypeError("dynasty.gens values must be Gens")
            if gens.id != gens_id:
                raise ValueError(f"gens key {gens_id!r} does not match gens id {gens.id!r}")
            result[gens_id] = gens
        if not result:
            raise ValueError("dynasty.gens must not be empty")
        return result

    @staticmethod
    def _normalize_characters(value: Mapping[str, Character]) -> dict[str, Character]:
        if not isinstance(value, Mapping):
            raise TypeError("dynasty.characters must be a mapping")
        result: dict[str, Character] = {}
        for character_id, character in value.items():
            require_id(character_id, field="dynasty.characters.key")
            if not isinstance(character, Character):
                raise TypeError("dynasty.characters values must be Character")
            if character.id != character_id:
                raise ValueError(
                    f"character key {character_id!r} does not match character id {character.id!r}"
                )
            result[character_id] = character
        if not result:
            raise ValueError("dynasty.characters must not be empty")
        return result

    @staticmethod
    def _normalize_wills(value: Mapping[str, Will]) -> dict[str, Will]:
        if not isinstance(value, Mapping):
            raise TypeError("dynasty.wills must be a mapping")
        result: dict[str, Will] = {}
        testators: set[str] = set()
        for will_id, will in value.items():
            require_id(will_id, field="dynasty.wills.key")
            if not isinstance(will, Will):
                raise TypeError("dynasty.wills values must be Will")
            if will.id != will_id:
                raise ValueError(f"will key {will_id!r} does not match will id {will.id!r}")
            if will.testator_id in testators:
                raise ValueError(f"duplicate will for testator {will.testator_id!r}")
            testators.add(will.testator_id)
            result[will_id] = will
        return result

    @staticmethod
    def _normalize_rivalries(value: Mapping[str, Rivalry]) -> dict[str, Rivalry]:
        if not isinstance(value, Mapping):
            raise TypeError("dynasty.rivalries must be a mapping")
        result: dict[str, Rivalry] = {}
        for rivalry_id, rivalry in value.items():
            require_id(rivalry_id, field="dynasty.rivalries.key")
            if not isinstance(rivalry, Rivalry):
                raise TypeError("dynasty.rivalries values must be Rivalry")
            if rivalry.id != rivalry_id:
                raise ValueError(
                    f"rivalry key {rivalry_id!r} does not match rivalry id {rivalry.id!r}"
                )
            result[rivalry_id] = rivalry
        return result

    # -- lookups -------------------------------------------------------------

    @property
    def active_character(self) -> Character:
        """The currently played character."""
        return self.characters[self.active_character_id]

    @property
    def active_gens(self) -> Gens:
        """The gens of the active character."""
        return self.gens[self.active_character.gens_id]

    def character(self, character_id: str) -> Character:
        """Return one character or raise ``KeyError``."""
        try:
            return self.characters[character_id]
        except KeyError as exc:
            raise KeyError(f"unknown character: {character_id}") from exc

    def gens_of(self, character_id: str) -> Gens:
        """Return the gens a character belongs to."""
        return self.gens[self.character(character_id).gens_id]

    def members_of(self, gens_id: str) -> tuple[Character, ...]:
        """Return every member of a gens sorted by id."""
        return tuple(
            sorted(
                (
                    character
                    for character in self.characters.values()
                    if character.gens_id == gens_id
                ),
                key=lambda character: character.id,
            )
        )

    def living_members_of(self, gens_id: str) -> tuple[Character, ...]:
        """Return every living member of a gens sorted by id."""
        return tuple(character for character in self.members_of(gens_id) if character.alive)

    def living_male_members_of(self, gens_id: str) -> tuple[Character, ...]:
        """Return living legitimate male members of a gens sorted by id."""
        return tuple(
            character
            for character in self.living_members_of(gens_id)
            if character.is_male and character.legitimate
        )

    # -- mutations -----------------------------------------------------------

    def add_character(self, character: Character) -> None:
        """Register a new character."""
        if not isinstance(character, Character):
            raise TypeError("dynasty.add_character expects a Character")
        if character.id in self.characters:
            raise ValueError(f"duplicate character id: {character.id}")
        if character.gens_id not in self.gens:
            raise ValueError(f"character {character.id!r} belongs to unknown gens")
        self.characters[character.id] = character

    def replace_character(self, character: Character) -> None:
        """Replace one character value, for example after death."""
        if character.id not in self.characters:
            raise KeyError(f"unknown character: {character.id}")
        self.characters[character.id] = character

    def mark_dead(self, character_id: str, tick: Tick | int) -> Character:
        """Mark a character dead and return the updated value."""
        character = self.character(character_id)
        if not character.alive:
            return character
        death_tick = Tick(require_int(tick, field="death_tick"))
        updated = replace(character, alive=False, death_tick=death_tick)
        self.characters[character_id] = updated
        return updated

    def set_active_character(self, character_id: str) -> None:
        """Make a living character the active one."""
        character = self.character(character_id)
        if not character.alive:
            raise ValueError(f"cannot activate dead character {character_id!r}")
        self.active_character_id = CharacterId(character.id)

    def will_of(self, testator_id: str) -> Will | None:
        """Return the last will of a testator, if any."""
        for will in self.wills.values():
            if will.testator_id == testator_id:
                return will
        return None

    def set_will(self, will: Will) -> None:
        """Replace a testator's will with a new one."""
        if not isinstance(will, Will):
            raise TypeError("dynasty.set_will expects a Will")
        previous = self.will_of(will.testator_id)
        if previous is not None:
            del self.wills[previous.id]
        self.wills[will.id] = will

    def add_rivalry(self, rivalry: Rivalry) -> None:
        """Register a rivalry, replacing a previous one with the same id."""
        if not isinstance(rivalry, Rivalry):
            raise TypeError("dynasty.add_rivalry expects a Rivalry")
        self.rivalries[rivalry.id] = rivalry

    def rivalries_of(self, character_id: str) -> tuple[Rivalry, ...]:
        """Return active rivalries held by a character sorted by id."""
        return tuple(
            sorted(
                (
                    rivalry
                    for rivalry in self.rivalries.values()
                    if rivalry.character_id == character_id and rivalry.active
                ),
                key=lambda rivalry: rivalry.id,
            )
        )
