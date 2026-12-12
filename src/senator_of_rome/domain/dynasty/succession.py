"""Deterministic agnatic succession and resentment of a bypassed heir."""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.core.ids import CharacterId
from senator_of_rome.domain.dynasty.character import Character, Personality
from senator_of_rome.domain.dynasty.rules import SuccessionRules
from senator_of_rome.domain.dynasty.state import DynastyState


@dataclass(frozen=True, slots=True)
class HeirResolution:
    """Who inherits and whether a will overrode the default law."""

    heir_id: CharacterId
    via_will: bool
    bypassed: tuple[CharacterId, ...] = ()


def _birth_key(character: Character) -> tuple[int, int, int]:
    return character.birth.chronological_key()


def _children(dynasty: DynastyState, parent_id: str) -> tuple[Character, ...]:
    return tuple(
        sorted(
            (
                character
                for character in dynasty.characters.values()
                if character.father_id == parent_id
            ),
            key=lambda character: (_birth_key(character), character.id),
        )
    )


def _male_line_candidates(
    dynasty: DynastyState,
    character_id: str,
) -> tuple[Character, ...]:
    """Return living legitimate male descendants in male-line primogeniture order.

    The recursion walks every son, alive or dead, so a dead elder son's sons are
    considered before the deceased's younger son.
    """
    ordered: list[Character] = []

    def visit(parent_id: str) -> None:
        for child in _children(dynasty, parent_id):
            if child.is_male and child.legitimate and child.alive:
                ordered.append(child)
            visit(child.id)

    visit(character_id)
    return tuple(ordered)


def _father_line_ancestors(
    dynasty: DynastyState,
    character_id: str,
) -> dict[str, int]:
    """Return father-line ancestors mapped to their distance from the character."""
    ancestors: dict[str, int] = {}
    current = dynasty.character(character_id)
    distance = 0
    while current.father_id is not None:
        distance += 1
        parent_id = current.father_id
        ancestors[parent_id] = distance
        current = dynasty.character(parent_id)
    return ancestors


def _kinship_distance(dynasty: DynastyState, first_id: str, second_id: str) -> int | None:
    ancestors = _father_line_ancestors(dynasty, first_id)
    current = dynasty.character(second_id)
    distance = 0
    while current.id not in ancestors:
        if current.father_id is None:
            return None
        current = dynasty.character(current.father_id)
        distance += 1
    return distance + ancestors[current.id]


def legal_heir(dynasty: DynastyState, deceased_id: str) -> CharacterId | None:
    """Return the default agnatic heir for a deceased character.

    Direct male-line descendants inherit first in primogeniture order. If there
    are none, the nearest living legitimate male agnate inherits. The final
    fallback is the oldest living legitimate male of the gens; a gens without
    such a member has no legal heir.
    """
    deceased = dynasty.character(deceased_id)
    descendants = _male_line_candidates(dynasty, deceased_id)
    if descendants:
        return CharacterId(descendants[0].id)

    ancestors = set(_father_line_ancestors(dynasty, deceased_id))
    candidates = [
        character
        for character in dynasty.living_male_members_of(deceased.gens_id)
        if character.id != deceased_id and character.id not in ancestors
    ]
    if not candidates:
        return None

    ranked: list[tuple[int, tuple[int, int, int], str]] = []
    for candidate in candidates:
        distance = _kinship_distance(dynasty, deceased_id, candidate.id)
        # Characters with no shared father-line ancestor in the authored tree
        # fall back to the oldest living agnate (ADR-0017).
        rank = distance if distance is not None else 10_000
        ranked.append((rank, _birth_key(candidate), candidate.id))
    ranked.sort()
    return CharacterId(ranked[0][2])


def resolve_heir(dynasty: DynastyState, deceased_id: str) -> HeirResolution | None:
    """Choose the heir, letting a valid will override the default law."""
    law_heir = legal_heir(dynasty, deceased_id)
    will = dynasty.will_of(deceased_id)
    if will is not None:
        heir = dynasty.character(will.heir_id)
        if heir.alive and heir.gens_id == dynasty.character(deceased_id).gens_id:
            bypassed = (
                () if law_heir is None or law_heir == will.heir_id else (CharacterId(law_heir),)
            )
            return HeirResolution(
                heir_id=CharacterId(will.heir_id),
                via_will=True,
                bypassed=bypassed,
            )
    if law_heir is None:
        return None
    return HeirResolution(heir_id=law_heir, via_will=False)


def resentment_for(personality: Personality, rules: SuccessionRules) -> int:
    """Return hidden resentment produced by being bypassed in a will.

    Ambition increases resentment; loyalty and family bond suppress it. Weights
    are content percentages, so the result stays integer and deterministic.
    """
    score = rules.resentment_base
    score += personality.ambition * rules.ambition_weight_percent // 100
    score -= personality.loyalty * rules.loyalty_weight_percent // 100
    score -= personality.bond * rules.bond_weight_percent // 100
    return max(0, min(100, score))
