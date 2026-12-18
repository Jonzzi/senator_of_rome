"""Apply a character's death and resolve succession."""

from __future__ import annotations

from dataclasses import dataclass

from senator_of_rome.application.ports.content import ContentPort
from senator_of_rome.application.resolvers.information import create_fact, schedule_message
from senator_of_rome.core.ids import CharacterId, EntityKind, EntityRef, GensId
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.dynasty.rivalry import Rivalry
from senator_of_rome.domain.dynasty.rules import SuccessionRules
from senator_of_rome.domain.dynasty.succession import resentment_for, resolve_heir
from senator_of_rome.domain.endgame.chronicle import ChronicleEntry
from senator_of_rome.domain.endgame.state import EndgameReason
from senator_of_rome.domain.information.archive import ArchiveEntry, ArchiveKind
from senator_of_rome.domain.information.facts import Secrecy
from senator_of_rome.domain.information.state import KnowledgeState

BYPASSED_REASON_KEY = "rivalry.reason.bypassed"


@dataclass(frozen=True, slots=True)
class DeathOutcome:
    """What happened after one character died."""

    character_id: CharacterId
    was_active: bool
    heir_id: CharacterId | None
    active_changed: bool
    gens_extinct: bool


def apply_death(
    state: CampaignState,
    character_id: str,
    *,
    tick: Tick,
    content: ContentPort,
    succession_rules: SuccessionRules,
) -> DeathOutcome:
    """Mark a character dead, transfer the campaign and record the consequences.

    Only the active character triggers succession. Other deaths are recorded
    and, when the active character is alive, reported by letter.
    """
    dynasty = state.dynasty
    character = dynasty.character(character_id)
    if not character.alive:
        return DeathOutcome(
            character_id=CharacterId(character.id),
            was_active=character.id == dynasty.active_character_id,
            heir_id=None,
            active_changed=False,
            gens_extinct=state.endgame.is_extinct,
        )

    was_active = character.id == dynasty.active_character_id
    gens_id = character.gens_id
    is_active_gens = gens_id == dynasty.active_gens.id
    age = character.age_at(content.calendar_info.calendar.to_date(tick).historical_year)
    dynasty.mark_dead(character.id, tick)
    dynasty.end_marriages_of(character.id, tick)
    dynasty.ensure_head_of_gens(gens_id)

    if is_active_gens:
        create_fact(
            state,
            kind="character_died",
            tick=tick,
            subjects=(EntityRef(kind=EntityKind.CHARACTER, entity_id=character.id),),
            data={"age": age, "gens_id": gens_id, "was_active": was_active},
            secrecy=Secrecy.PUBLIC,
        )
    state.chronicle.add(
        ChronicleEntry(
            tick=tick,
            event_type="character_died",
            summary_key="chronicle.character_died",
            data={"character_id": character.id, "age": age, "gens_id": gens_id},
        )
    )

    if not was_active:
        if is_active_gens and dynasty.active_character.alive:
            _notify_kin_death(state, content, tick)
        return DeathOutcome(
            character_id=CharacterId(character.id),
            was_active=False,
            heir_id=None,
            active_changed=False,
            gens_extinct=False,
        )

    resolution = resolve_heir(dynasty, character.id)
    if resolution is None:
        state.endgame.finish(tick, reason=EndgameReason.GENS_EXTINCT)
        state.chronicle.add(
            ChronicleEntry(
                tick=tick,
                event_type="gens_extinct",
                summary_key="chronicle.gens_extinct",
                data={"gens_id": gens_id, "character_id": character.id},
            )
        )
        return DeathOutcome(
            character_id=CharacterId(character.id),
            was_active=True,
            heir_id=None,
            active_changed=False,
            gens_extinct=True,
        )

    heir = dynasty.character(resolution.heir_id)
    predecessor_actor = dynasty.active_character_id
    dynasty.set_active_character(heir.id)
    _transfer_map_knowledge(state, predecessor_actor, heir.id)
    state.information.add_archive(
        ArchiveEntry(
            id=state.information.next_id("archive"),
            gens_id=GensId(gens_id),
            kind=ArchiveKind.RECORD,
            created_tick=tick,
            title_key="archive.succession.title",
            note_key="archive.succession.note",
        )
    )
    state.chronicle.add(
        ChronicleEntry(
            tick=tick,
            event_type="succession",
            summary_key="chronicle.succession",
            data={
                "deceased_id": character.id,
                "heir_id": heir.id,
                "gens_id": gens_id,
                "via_will": resolution.via_will,
            },
        )
    )
    create_fact(
        state,
        kind="succession",
        tick=tick,
        subjects=(
            EntityRef(kind=EntityKind.CHARACTER, entity_id=character.id),
            EntityRef(kind=EntityKind.CHARACTER, entity_id=heir.id),
        ),
        data={"via_will": resolution.via_will},
        secrecy=Secrecy.RESTRICTED,
    )

    for bypassed_id in resolution.bypassed:
        _maybe_create_rivalry(
            state,
            character_id=bypassed_id,
            against_id=heir.id,
            tick=tick,
            content=content,
            rules=succession_rules,
        )

    return DeathOutcome(
        character_id=CharacterId(character.id),
        was_active=True,
        heir_id=CharacterId(heir.id),
        active_changed=True,
        gens_extinct=False,
    )


def _transfer_map_knowledge(
    state: CampaignState,
    predecessor_actor: str,
    heir_id: str,
) -> None:
    """Give the heir the predecessor's map perception, not their beliefs."""
    if heir_id in state.information.knowledge:
        return
    predecessor = state.information.for_actor(predecessor_actor)
    state.information.knowledge[heir_id] = KnowledgeState(
        actor_id=heir_id,
        known_provinces=predecessor.known_provinces,
        perceived_owners=dict(predecessor.perceived_owners),
        contested=predecessor.contested,
    )


def _notify_kin_death(state: CampaignState, content: ContentPort, tick: Tick) -> None:
    try:
        definition = content.message_definition("kin_death_notice")
    except KeyError:
        return
    schedule_message(
        state,
        definition,
        recipient=state.dynasty.active_character_id,
        delay_ticks=0,
    )


def _maybe_create_rivalry(
    state: CampaignState,
    *,
    character_id: str,
    against_id: str,
    tick: Tick,
    content: ContentPort,
    rules: SuccessionRules,
) -> None:
    bypassed = state.dynasty.character(character_id)
    if not bypassed.alive:
        return
    resentment = resentment_for(bypassed.personality, rules)
    if resentment < rules.rivalry_threshold:
        return
    rivalry_id = f"rivalry_{character_id}_{against_id}"
    rivalry = Rivalry(
        id=rivalry_id,
        character_id=CharacterId(character_id),
        against_id=CharacterId(against_id),
        reason_key=BYPASSED_REASON_KEY,
        created_tick=tick,
        resentment=resentment,
    )
    state.dynasty.add_rivalry(rivalry)
    create_fact(
        state,
        kind="rivalry",
        tick=tick,
        subjects=(
            EntityRef(kind=EntityKind.CHARACTER, entity_id=character_id),
            EntityRef(kind=EntityKind.CHARACTER, entity_id=against_id),
        ),
        data={"reason": BYPASSED_REASON_KEY, "resentment": resentment},
        secrecy=Secrecy.SECRET,
    )
    try:
        definition = content.message_definition("rivalry_notice")
    except KeyError:
        return
    schedule_message(
        state,
        definition,
        recipient=state.dynasty.active_character_id,
        delay_ticks=1,
    )
