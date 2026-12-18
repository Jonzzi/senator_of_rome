"""Saved dynasty state: gens, characters, wills and rivalries."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from senator_of_rome.core._validation import require_int
from senator_of_rome.core.ids import CharacterId, require_id
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.dynasty.character import Character, CharacterStatus
from senator_of_rome.domain.dynasty.gens import Gens
from senator_of_rome.domain.dynasty.marriage import Marriage, MarriageStatus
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
    marriages: dict[str, Marriage] = field(default_factory=dict)
    sequences: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.active_character_id = CharacterId(
            require_id(self.active_character_id, field="dynasty.active_character_id")
        )
        self.gens = self._normalize_gens(self.gens)
        self.characters = self._normalize_characters(self.characters)
        self.wills = self._normalize_wills(self.wills)
        self.rivalries = self._normalize_rivalries(self.rivalries)
        self.marriages = self._normalize_marriages(self.marriages)
        self.sequences = self._normalize_sequences(self.sequences)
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
        self._validate_marriages()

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

    @staticmethod
    def _normalize_marriages(value: Mapping[str, Marriage]) -> dict[str, Marriage]:
        if not isinstance(value, Mapping):
            raise TypeError("dynasty.marriages must be a mapping")
        result: dict[str, Marriage] = {}
        for marriage_id, marriage in value.items():
            require_id(marriage_id, field="dynasty.marriages.key")
            if not isinstance(marriage, Marriage):
                raise TypeError("dynasty.marriages values must be Marriage")
            if marriage.id != marriage_id:
                raise ValueError(
                    f"marriage key {marriage_id!r} does not match marriage id {marriage.id!r}"
                )
            result[marriage_id] = marriage
        return result

    @staticmethod
    def _normalize_sequences(value: Mapping[str, int]) -> dict[str, int]:
        if not isinstance(value, Mapping):
            raise TypeError("dynasty.sequences must be a mapping")
        result: dict[str, int] = {}
        for key, raw in value.items():
            require_id(key, field="dynasty.sequences.key")
            number = require_int(raw, field=f"dynasty.sequences[{key}]")
            if number < 0:
                raise ValueError(f"dynasty.sequences[{key}] must be non-negative")
            result[key] = number
        return result

    def _validate_marriages(self) -> None:
        for character in self.characters.values():
            spouse_id = character.spouse_id
            if spouse_id is None:
                continue
            spouse = self.characters.get(spouse_id)
            if spouse is None:
                raise ValueError(
                    f"character {character.id!r} references unknown spouse {spouse_id!r}"
                )
            if spouse.spouse_id != character.id:
                raise ValueError(
                    f"spouse link between {character.id!r} and {spouse_id!r} is not mutual"
                )
            if spouse.sex is character.sex:
                raise ValueError(f"spouses {character.id!r} and {spouse_id!r} must be opposite sex")
        married_ids: set[str] = set()
        for marriage in self.marriages.values():
            husband = self.characters.get(marriage.husband_id)
            wife = self.characters.get(marriage.wife_id)
            if husband is None or wife is None:
                raise ValueError(f"marriage {marriage.id!r} references an unknown spouse")
            if not husband.is_male:
                raise ValueError(f"marriage {marriage.id!r} husband must be male")
            if wife.is_male:
                raise ValueError(f"marriage {marriage.id!r} wife must be female")
            if marriage.status is not MarriageStatus.ACTIVE:
                continue
            if husband.gens_id != wife.gens_id:
                raise ValueError(
                    f"active marriage {marriage.id!r} spouses belong to different gentes"
                )
            if husband.spouse_id != wife.id or wife.spouse_id != husband.id:
                raise ValueError(f"marriage {marriage.id!r} is not mirrored by spouse links")
            for character_id in (husband.id, wife.id):
                if character_id in married_ids:
                    raise ValueError(
                        f"character {character_id!r} has more than one active marriage"
                    )
                married_ids.add(character_id)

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

    def marriage(self, marriage_id: str) -> Marriage:
        """Return one marriage record or raise ``KeyError``."""
        try:
            return self.marriages[marriage_id]
        except KeyError as exc:
            raise KeyError(f"unknown marriage: {marriage_id}") from exc

    def active_marriage_of(self, character_id: str) -> Marriage | None:
        """Return the active marriage of a character, if any."""
        for marriage in self.marriages.values():
            if marriage.is_active and (
                marriage.husband_id == character_id or marriage.wife_id == character_id
            ):
                return marriage
        return None

    def active_marriages_of_gens(self, gens_id: str) -> tuple[Marriage, ...]:
        """Return active marriages whose husband belongs to ``gens_id``."""
        return tuple(
            sorted(
                (
                    marriage
                    for marriage in self.marriages.values()
                    if marriage.is_active
                    and self.characters[marriage.husband_id].gens_id == gens_id
                ),
                key=lambda marriage: marriage.id,
            )
        )

    def next_id(self, prefix: str) -> str:
        """Return the next deterministic ID with ``prefix`` and record the counter."""
        key = require_id(prefix, field="dynasty.sequences.prefix")
        value = self.sequences.get(key, 0) + 1
        self.sequences[key] = value
        return f"{key}_{value}"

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

    def add_marriage(self, husband_id: str, wife_id: str, tick: Tick | int) -> Marriage:
        """Marry an unmarried man and woman and move the wife into his gens."""
        husband = self.character(husband_id)
        wife = self.character(wife_id)
        if not husband.alive or not wife.alive:
            raise ValueError("both spouses must be alive to marry")
        if not husband.is_male or wife.is_male:
            raise ValueError("marriage requires a male husband and a female wife")
        if self.active_marriage_of(husband.id) is not None:
            raise ValueError(f"character {husband.id!r} is already married")
        if self.active_marriage_of(wife.id) is not None:
            raise ValueError(f"character {wife.id!r} is already married")
        marriage = Marriage(
            id=self.next_id("marriage"),
            husband_id=CharacterId(husband.id),
            wife_id=CharacterId(wife.id),
            start_tick=Tick(require_int(tick, field="marriage.start_tick")),
        )
        self.characters[husband.id] = replace(husband, spouse_id=CharacterId(wife.id))
        natal_gens_id = wife.natal_gens_id if wife.natal_gens_id is not None else wife.gens_id
        self.characters[wife.id] = replace(
            wife,
            gens_id=husband.gens_id,
            natal_gens_id=natal_gens_id,
            spouse_id=CharacterId(husband.id),
            status=_female_status(wife, married=True),
        )
        self.marriages[marriage.id] = marriage
        return marriage

    def end_marriage(
        self,
        marriage_id: str,
        tick: Tick | int,
        *,
        status: MarriageStatus = MarriageStatus.WIDOWED,
    ) -> Marriage:
        """End an active marriage and clear the living spouse's pointer."""
        marriage = self.marriage(marriage_id)
        if not marriage.is_active:
            return marriage
        end_tick = Tick(require_int(tick, field="marriage.end_tick"))
        updated = replace(marriage, status=status, end_tick=end_tick)
        self.marriages[marriage.id] = updated
        for spouse_id, other_id in (
            (marriage.husband_id, marriage.wife_id),
            (marriage.wife_id, marriage.husband_id),
        ):
            spouse = self.characters[spouse_id]
            if spouse.spouse_id == other_id:
                updated_spouse = replace(spouse, spouse_id=None)
                if (
                    spouse.id == marriage.wife_id
                    and spouse.alive
                    and status is MarriageStatus.WIDOWED
                ):
                    updated_spouse = replace(
                        updated_spouse,
                        status=_female_status(spouse, married=False),
                    )
                self.characters[spouse_id] = updated_spouse
        return updated

    def end_marriages_of(self, character_id: str, tick: Tick | int) -> None:
        """End every active marriage of a character, usually on death."""
        for marriage in tuple(self.marriages.values()):
            if marriage.is_active and (
                marriage.husband_id == character_id or marriage.wife_id == character_id
            ):
                self.end_marriage(marriage.id, tick)

    def children_of_marriage(self, marriage: Marriage) -> tuple[Character, ...]:
        """Return children of both spouses sorted by birth and id."""
        return tuple(
            sorted(
                (
                    character
                    for character in self.characters.values()
                    if character.father_id == marriage.husband_id
                    and character.mother_id == marriage.wife_id
                ),
                key=lambda character: (character.birth.chronological_key(), character.id),
            )
        )

    def set_head_of_gens(self, gens_id: str, character_id: str) -> Character:
        """Make one living male member the single head of a gens."""
        head = self.character(character_id)
        if head.gens_id != gens_id:
            raise ValueError("head of gens must belong to that gens")
        if not head.alive or not head.is_male or not head.legitimate:
            raise ValueError("head of gens must be a living legitimate male")
        for member in self.members_of(gens_id):
            if member.id == head.id:
                if not member.head_of_gens:
                    updated = replace(member, head_of_gens=True)
                    self.characters[member.id] = updated
                    head = updated
            elif member.head_of_gens:
                self.characters[member.id] = replace(member, head_of_gens=False)
        return head

    def ensure_head_of_gens(self, gens_id: str) -> Character | None:
        """Promote the senior living legitimate male when a gens has no head."""
        members = self.members_of(gens_id)
        current = [
            member
            for member in members
            if member.alive and member.is_male and member.legitimate and member.head_of_gens
        ]
        if current:
            if len(current) > 1:
                return self.set_head_of_gens(gens_id, current[0].id)
            return current[0]
        candidates = [
            member for member in members if member.alive and member.is_male and member.legitimate
        ]
        if not candidates:
            return None
        chosen = min(
            candidates,
            key=lambda member: (member.birth.chronological_key(), member.id),
        )
        return self.set_head_of_gens(gens_id, chosen.id)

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


def _female_status(character: Character, *, married: bool) -> CharacterStatus:
    if married:
        return CharacterStatus.WIFE
    if character.status in (CharacterStatus.WIFE, CharacterStatus.WIDOW):
        return CharacterStatus.WIDOW
    if character.status is not None:
        return character.status
    return CharacterStatus.DAUGHTER
