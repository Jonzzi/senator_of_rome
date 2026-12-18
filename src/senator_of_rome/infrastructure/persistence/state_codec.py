"""Encode and decode campaign state without duplicating domain models."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import TypeVar

from senator_of_rome.core.ids import (
    BeliefId,
    CampaignId,
    CharacterId,
    ClaimId,
    EntityKind,
    EntityRef,
    FactId,
    GensId,
    MessageId,
    ScenarioId,
    SecretId,
)
from senator_of_rome.core.rng import RngStreamState
from senator_of_rome.core.serialization import to_jsonable
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.campaign.meta import CampaignMeta
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.dynasty.birth import BirthDate
from senator_of_rome.domain.dynasty.character import (
    Attributes,
    Character,
    CharacterStatus,
    Personality,
    Sex,
)
from senator_of_rome.domain.dynasty.gens import Gens, Reputation, SocialClass
from senator_of_rome.domain.dynasty.marriage import Marriage, MarriageStatus
from senator_of_rome.domain.dynasty.rivalry import Rivalry
from senator_of_rome.domain.dynasty.state import DynastyState
from senator_of_rome.domain.dynasty.will import Will
from senator_of_rome.domain.endgame.chronicle import ChronicleEntry, ChronicleState
from senator_of_rome.domain.endgame.state import CampaignStatus, EndgameReason, EndgameState
from senator_of_rome.domain.information.archive import ArchiveEntry, ArchiveKind
from senator_of_rome.domain.information.beliefs import Belief, Confidence
from senator_of_rome.domain.information.claims import Claim, ClaimDisplay, ClaimTruth
from senator_of_rome.domain.information.facts import Fact, Secrecy
from senator_of_rome.domain.information.investigations import Investigation
from senator_of_rome.domain.information.messages import (
    Channel,
    DeliveryMode,
    Message,
    MessageCategory,
    MessageStatus,
)
from senator_of_rome.domain.information.secrets import Secret, SecretLayer
from senator_of_rome.domain.information.state import InformationState, KnowledgeState
from senator_of_rome.domain.information.values import Scalar
from senator_of_rome.domain.obligations.state import (
    Obligation,
    ObligationsState,
    ObligationStatus,
)
from senator_of_rome.domain.time.turn import Phase, TurnState
from senator_of_rome.domain.world.state import WorldState


class StateDecodeError(ValueError):
    """Raised when saved state JSON cannot be rebuilt into domain objects."""


EntityT = TypeVar("EntityT")


def encode_state(state: CampaignState) -> dict[str, object]:
    """Return a JSON-ready representation of the whole campaign state."""
    normalized = to_jsonable(state)
    if not isinstance(normalized, dict):
        raise TypeError(f"campaign state must be a mapping, got {type(normalized).__name__}")
    result: dict[str, object] = {}
    for key, value in normalized.items():
        if not isinstance(key, str):
            raise TypeError("campaign state keys must be strings")
        result[key] = value
    return result


def _mapping(value: object, field: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise StateDecodeError(f"{field}: expected object, got {type(value).__name__}")
    result: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise StateDecodeError(f"{field}: keys must be strings")
        result[key] = item
    return result


def _sequence(value: object, field: str) -> Sequence[object]:
    if not isinstance(value, (list, tuple)):
        raise StateDecodeError(f"{field}: expected array, got {type(value).__name__}")
    return value


def _required(mapping: Mapping[str, object], key: str, field: str) -> object:
    try:
        return mapping[key]
    except KeyError as exc:
        raise StateDecodeError(f"{field}.{key}: missing") from exc


def _string(mapping: Mapping[str, object], key: str, field: str) -> str:
    value = _required(mapping, key, field)
    if not isinstance(value, str):
        raise StateDecodeError(f"{field}.{key}: expected string, got {type(value).__name__}")
    return value


def _optional_string(mapping: Mapping[str, object], key: str, field: str) -> str | None:
    value = _required(mapping, key, field)
    if value is None:
        return None
    if not isinstance(value, str):
        raise StateDecodeError(f"{field}.{key}: expected string or null")
    return value


def _integer(mapping: Mapping[str, object], key: str, field: str) -> int:
    value = _required(mapping, key, field)
    if isinstance(value, bool) or not isinstance(value, int):
        raise StateDecodeError(f"{field}.{key}: expected integer, got {type(value).__name__}")
    return value


def _optional_integer(mapping: Mapping[str, object], key: str, field: str) -> int | None:
    value = _required(mapping, key, field)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise StateDecodeError(f"{field}.{key}: expected integer or null")
    return value


def _boolean(mapping: Mapping[str, object], key: str, field: str) -> bool:
    value = _required(mapping, key, field)
    if not isinstance(value, bool):
        raise StateDecodeError(f"{field}.{key}: expected boolean, got {type(value).__name__}")
    return value


def _string_tuple(mapping: Mapping[str, object], key: str, field: str) -> tuple[str, ...]:
    values = _sequence(_required(mapping, key, field), f"{field}.{key}")
    result: list[str] = []
    for index, item in enumerate(values):
        if not isinstance(item, str):
            raise StateDecodeError(f"{field}.{key}[{index}]: expected string")
        result.append(item)
    return tuple(result)


def _string_mapping(mapping: Mapping[str, object], key: str, field: str) -> dict[str, str]:
    values = _mapping(_required(mapping, key, field), f"{field}.{key}")
    result: dict[str, str] = {}
    for item_key, item_value in values.items():
        if not isinstance(item_value, str):
            raise StateDecodeError(f"{field}.{key}[{item_key}]: expected string")
        result[item_key] = item_value
    return result


def _integer_mapping(mapping: Mapping[str, object], key: str, field: str) -> dict[str, int]:
    values = _mapping(_required(mapping, key, field), f"{field}.{key}")
    result: dict[str, int] = {}
    for item_key, item_value in values.items():
        if isinstance(item_value, bool) or not isinstance(item_value, int):
            raise StateDecodeError(f"{field}.{key}[{item_key}]: expected integer")
        result[item_key] = item_value
    return result


def _scalar_mapping(mapping: Mapping[str, object], key: str, field: str) -> dict[str, Scalar]:
    values = _mapping(_required(mapping, key, field), f"{field}.{key}")
    result: dict[str, Scalar] = {}
    for item_key, item_value in values.items():
        if isinstance(item_value, (str, bool, int)):
            result[item_key] = item_value
        else:
            raise StateDecodeError(
                f"{field}.{key}[{item_key}]: expected string, integer or boolean"
            )
    return result


def _entity_ref(value: object, field: str) -> EntityRef:
    data = _mapping(value, field)
    kind = _string(data, "kind", field)
    entity_id = _string(data, "entity_id", field)
    try:
        return EntityRef(kind=EntityKind(kind), entity_id=entity_id)
    except (TypeError, ValueError) as exc:
        raise StateDecodeError(f"{field}: invalid entity reference: {exc}") from exc


def _entity_refs(
    mapping: Mapping[str, object],
    key: str,
    field: str,
) -> tuple[EntityRef, ...]:
    values = _sequence(_required(mapping, key, field), f"{field}.{key}")
    return tuple(_entity_ref(item, f"{field}.{key}[{index}]") for index, item in enumerate(values))


def _decode_fact(value: object, field: str) -> Fact:
    data = _mapping(value, field)
    return Fact(
        id=FactId(_string(data, "id", field)),
        tick=Tick(_integer(data, "tick", field)),
        kind=_string(data, "kind", field),
        subjects=_entity_refs(data, "subjects", field),
        data=_scalar_mapping(data, "data", field),
        secrecy=Secrecy(_string(data, "secrecy", field)),
    )


def _decode_claim(value: object, field: str) -> Claim:
    data = _mapping(value, field)
    fact_id = _optional_string(data, "fact_id", field)
    return Claim(
        id=ClaimId(_string(data, "id", field)),
        fact_id=None if fact_id is None else FactId(fact_id),
        statement_key=_string(data, "statement_key", field),
        subjects=_entity_refs(data, "subjects", field),
        data=_scalar_mapping(data, "data", field),
        truth=ClaimTruth(_string(data, "truth", field)),
        secrecy=Secrecy(_string(data, "secrecy", field)),
        display=ClaimDisplay(_string(data, "display", field)),
        created_tick=Tick(_integer(data, "created_tick", field)),
    )


def _decode_belief(value: object, field: str) -> Belief:
    data = _mapping(value, field)
    source = _optional_string(data, "source_message_id", field)
    return Belief(
        id=BeliefId(_string(data, "id", field)),
        actor_id=_string(data, "actor_id", field),
        claim_id=ClaimId(_string(data, "claim_id", field)),
        confidence=Confidence(_string(data, "confidence", field)),
        learned_tick=Tick(_integer(data, "learned_tick", field)),
        source_message_id=None if source is None else MessageId(source),
    )


def _decode_message(value: object, field: str) -> Message:
    data = _mapping(value, field)
    sender_raw = _required(data, "sender", field)
    sender = None if sender_raw is None else _entity_ref(sender_raw, f"{field}.sender")
    claim_ids = _string_tuple(data, "claim_ids", field)
    delivered = _optional_integer(data, "delivered_tick", field)
    read = _optional_integer(data, "read_tick", field)
    answered = _optional_integer(data, "answered_tick", field)
    return Message(
        id=MessageId(_string(data, "id", field)),
        kind=_string(data, "kind", field),
        category=MessageCategory(_string(data, "category", field)),
        sender=sender,
        recipient=_string(data, "recipient", field),
        channel=Channel(_string(data, "channel", field)),
        delivery=DeliveryMode(_string(data, "delivery", field)),
        claim_ids=tuple(ClaimId(claim_id) for claim_id in claim_ids),
        created_tick=Tick(_integer(data, "created_tick", field)),
        deliver_tick=Tick(_integer(data, "deliver_tick", field)),
        urgency=_integer(data, "urgency", field),
        importance=_integer(data, "importance", field),
        reliability=_integer(data, "reliability", field),
        status=MessageStatus(_string(data, "status", field)),
        delivered_tick=None if delivered is None else Tick(delivered),
        read_tick=None if read is None else Tick(read),
        answered_tick=None if answered is None else Tick(answered),
    )


def _decode_secret(value: object, field: str) -> Secret:
    data = _mapping(value, field)
    return Secret(
        id=SecretId(_string(data, "id", field)),
        fact_ids=tuple(FactId(fact_id) for fact_id in _string_tuple(data, "fact_ids", field)),
        layer=SecretLayer(_string(data, "layer", field)),
        known_by=_string_tuple(data, "known_by", field),
    )


def _decode_archive(value: object, field: str) -> ArchiveEntry:
    data = _mapping(value, field)
    source = _optional_string(data, "source_message_id", field)
    return ArchiveEntry(
        id=_string(data, "id", field),
        gens_id=GensId(_string(data, "gens_id", field)),
        kind=ArchiveKind(_string(data, "kind", field)),
        created_tick=Tick(_integer(data, "created_tick", field)),
        title_key=_string(data, "title_key", field),
        note_key=_string(data, "note_key", field),
        source_message_id=None if source is None else MessageId(source),
    )


def _decode_investigation(value: object, field: str) -> Investigation:
    data = _mapping(value, field)
    layers = tuple(SecretLayer(item) for item in _string_tuple(data, "discovered_layers", field))
    return Investigation(
        id=_string(data, "id", field),
        secret_id=SecretId(_string(data, "secret_id", field)),
        actor_id=_string(data, "actor_id", field),
        started_tick=Tick(_integer(data, "started_tick", field)),
        discovered_layers=layers,
    )


def _decode_entity_map(
    value: object,
    field: str,
    decode: Callable[[object, str], EntityT],
) -> dict[str, EntityT]:
    records = _mapping(value, field)
    result: dict[str, EntityT] = {}
    for entry_id, item in records.items():
        result[entry_id] = decode(item, f"{field}[{entry_id}]")
    return result


def _decode_meta(value: object) -> CampaignMeta:
    data = _mapping(value, "state.meta")
    return CampaignMeta(
        campaign_id=CampaignId(_string(data, "campaign_id", "state.meta")),
        campaign_seed=_integer(data, "campaign_seed", "state.meta"),
        scenario_id=ScenarioId(_string(data, "scenario_id", "state.meta")),
        content_version=_string(data, "content_version", "state.meta"),
        schema_version=_integer(data, "schema_version", "state.meta"),
        created_tick=Tick(_integer(data, "created_tick", "state.meta")),
    )


def _decode_turn(value: object) -> TurnState:
    data = _mapping(value, "state.turn")
    finished = _required(data, "finished", "state.turn")
    if not isinstance(finished, bool):
        raise StateDecodeError("state.turn.finished: expected boolean")
    return TurnState(
        index=_integer(data, "index", "state.turn"),
        phase=Phase(_string(data, "phase", "state.turn")),
        ap_total=_integer(data, "ap_total", "state.turn"),
        ap_remaining=_integer(data, "ap_remaining", "state.turn"),
        span_ticks=_integer(data, "span_ticks", "state.turn"),
        finished=finished,
    )


def _decode_rng_streams(value: object) -> tuple[RngStreamState, ...]:
    records = _sequence(value, "state.rng_streams")
    result: list[RngStreamState] = []
    for index, item in enumerate(records):
        field = f"state.rng_streams[{index}]"
        data = _mapping(item, field)
        raw_state = _sequence(_required(data, "state", field), f"{field}.state")
        numbers: list[int] = []
        for state_index, state_value in enumerate(raw_state):
            if isinstance(state_value, bool) or not isinstance(state_value, int):
                raise StateDecodeError(f"{field}.state[{state_index}]: expected integer")
            numbers.append(state_value)
        result.append(
            RngStreamState(
                name=_string(data, "name", field),
                context=_string(data, "context", field),
                version=_integer(data, "version", field),
                state=numbers,
                gauss_next=_optional_string(data, "gauss_next", field),
            )
        )
    return tuple(result)


def _decode_world(value: object) -> WorldState:
    data = _mapping(value, "state.world")
    return WorldState(
        controllers=_string_mapping(data, "controllers", "state.world"),
        contested=_string_tuple(data, "contested", "state.world"),
    )


def _decode_birth(value: object, field: str) -> BirthDate:
    data = _mapping(value, field)
    return BirthDate(
        year=_integer(data, "year", field),
        month=_integer(data, "month", field),
        half=_integer(data, "half", field),
    )


def _decode_personality(value: object, field: str) -> Personality:
    data = _mapping(value, field)
    return Personality(
        ambition=_integer(data, "ambition", field),
        loyalty=_integer(data, "loyalty", field),
        bond=_integer(data, "bond", field),
    )


def _decode_gens(value: object, field: str) -> Gens:
    data = _mapping(value, field)
    reputation = _mapping(_required(data, "reputation", field), f"{field}.reputation")
    return Gens(
        id=GensId(_string(data, "id", field)),
        succession_law=_string(data, "succession_law", field),
        social_class=SocialClass(_string(data, "social_class", field)),
        reputation=Reputation(
            plebs=_integer(reputation, "plebs", f"{field}.reputation"),
            senate=_integer(reputation, "senate", f"{field}.reputation"),
            army=_integer(reputation, "army", f"{field}.reputation"),
            priests=_integer(reputation, "priests", f"{field}.reputation"),
        ),
        relations=_integer_mapping(data, "relations", field),
    )


def _decode_attributes(value: object, field: str) -> Attributes:
    data = _mapping(value, field)
    return Attributes(
        virtus=_integer(data, "virtus", field),
        prudentia=_integer(data, "prudentia", field),
        gratia=_integer(data, "gratia", field),
        astutia=_integer(data, "astutia", field),
        fama=_integer(data, "fama", field),
        pietas=_integer(data, "pietas", field),
    )


def _decode_character(value: object, field: str) -> Character:
    data = _mapping(value, field)
    father = _optional_string(data, "father_id", field)
    mother = _optional_string(data, "mother_id", field)
    spouse = _optional_string(data, "spouse_id", field)
    natal_gens = _optional_string(data, "natal_gens_id", field)
    office = _optional_string(data, "office", field)
    status = _optional_string(data, "status", field)
    death_tick = _optional_integer(data, "death_tick", field)
    name_key = _optional_string(data, "name_key", field)
    return Character(
        id=CharacterId(_string(data, "id", field)),
        gens_id=GensId(_string(data, "gens_id", field)),
        birth=_decode_birth(_required(data, "birth", field), f"{field}.birth"),
        sex=Sex(_string(data, "sex", field)),
        father_id=None if father is None else CharacterId(father),
        mother_id=None if mother is None else CharacterId(mother),
        legitimate=_boolean(data, "legitimate", field),
        traits=_string_tuple(data, "traits", field),
        personality=_decode_personality(
            _required(data, "personality", field),
            f"{field}.personality",
        ),
        attributes=_decode_attributes(
            _required(data, "attributes", field),
            f"{field}.attributes",
        ),
        status=None if status is None else CharacterStatus(status),
        head_of_gens=_boolean(data, "head_of_gens", field),
        office=office,
        former_offices=_string_tuple(data, "former_offices", field),
        epithets=_string_tuple(data, "epithets", field),
        natal_gens_id=None if natal_gens is None else GensId(natal_gens),
        spouse_id=None if spouse is None else CharacterId(spouse),
        alive=_boolean(data, "alive", field),
        death_tick=None if death_tick is None else Tick(death_tick),
        name_key=name_key,
    )


def _decode_marriage(value: object, field: str) -> Marriage:
    data = _mapping(value, field)
    end_tick = _optional_integer(data, "end_tick", field)
    return Marriage(
        id=_string(data, "id", field),
        husband_id=CharacterId(_string(data, "husband_id", field)),
        wife_id=CharacterId(_string(data, "wife_id", field)),
        start_tick=Tick(_integer(data, "start_tick", field)),
        end_tick=None if end_tick is None else Tick(end_tick),
        status=MarriageStatus(_string(data, "status", field)),
    )


def _decode_will(value: object, field: str) -> Will:
    data = _mapping(value, field)
    return Will(
        id=_string(data, "id", field),
        testator_id=CharacterId(_string(data, "testator_id", field)),
        heir_id=CharacterId(_string(data, "heir_id", field)),
        written_tick=Tick(_integer(data, "written_tick", field)),
    )


def _decode_rivalry(value: object, field: str) -> Rivalry:
    data = _mapping(value, field)
    return Rivalry(
        id=_string(data, "id", field),
        character_id=CharacterId(_string(data, "character_id", field)),
        against_id=CharacterId(_string(data, "against_id", field)),
        reason_key=_string(data, "reason_key", field),
        created_tick=Tick(_integer(data, "created_tick", field)),
        resentment=_integer(data, "resentment", field),
        active=_boolean(data, "active", field),
    )


def _decode_dynasty(value: object) -> DynastyState:
    data = _mapping(value, "state.dynasty")
    return DynastyState(
        active_character_id=CharacterId(_string(data, "active_character_id", "state.dynasty")),
        gens=_decode_entity_map(
            _required(data, "gens", "state.dynasty"),
            "state.dynasty.gens",
            _decode_gens,
        ),
        characters=_decode_entity_map(
            _required(data, "characters", "state.dynasty"),
            "state.dynasty.characters",
            _decode_character,
        ),
        wills=_decode_entity_map(
            _required(data, "wills", "state.dynasty"),
            "state.dynasty.wills",
            _decode_will,
        ),
        rivalries=_decode_entity_map(
            _required(data, "rivalries", "state.dynasty"),
            "state.dynasty.rivalries",
            _decode_rivalry,
        ),
        marriages=_decode_entity_map(
            _required(data, "marriages", "state.dynasty"),
            "state.dynasty.marriages",
            _decode_marriage,
        ),
        sequences=_integer_mapping(data, "sequences", "state.dynasty"),
    )


def _decode_knowledge(value: object, field: str) -> KnowledgeState:
    data = _mapping(value, field)
    return KnowledgeState(
        actor_id=_string(data, "actor_id", field),
        known_provinces=_string_tuple(data, "known_provinces", field),
        perceived_owners=_string_mapping(data, "perceived_owners", field),
        contested=_string_tuple(data, "contested", field),
    )


def _decode_information(value: object) -> InformationState:
    data = _mapping(value, "state.information")
    knowledge_data = _mapping(
        _required(data, "knowledge", "state.information"),
        "state.information.knowledge",
    )
    knowledge: dict[str, KnowledgeState] = {}
    for actor_id, item in knowledge_data.items():
        knowledge[actor_id] = _decode_knowledge(
            item,
            f"state.information.knowledge[{actor_id}]",
        )
    beliefs_data = _sequence(
        _required(data, "beliefs", "state.information"),
        "state.information.beliefs",
    )
    messages_data = _sequence(
        _required(data, "messages", "state.information"),
        "state.information.messages",
    )
    return InformationState(
        knowledge=knowledge,
        facts=_decode_entity_map(
            _required(data, "facts", "state.information"),
            "state.information.facts",
            _decode_fact,
        ),
        claims=_decode_entity_map(
            _required(data, "claims", "state.information"),
            "state.information.claims",
            _decode_claim,
        ),
        beliefs=tuple(
            _decode_belief(item, f"state.information.beliefs[{index}]")
            for index, item in enumerate(beliefs_data)
        ),
        messages=tuple(
            _decode_message(item, f"state.information.messages[{index}]")
            for index, item in enumerate(messages_data)
        ),
        secrets=_decode_entity_map(
            _required(data, "secrets", "state.information"),
            "state.information.secrets",
            _decode_secret,
        ),
        investigations=_decode_entity_map(
            _required(data, "investigations", "state.information"),
            "state.information.investigations",
            _decode_investigation,
        ),
        archives=_decode_entity_map(
            _required(data, "archives", "state.information"),
            "state.information.archives",
            _decode_archive,
        ),
        sequences=_integer_mapping(data, "sequences", "state.information"),
    )


def _decode_obligations(value: object) -> ObligationsState:
    data = _mapping(value, "state.obligations")
    entries = _sequence(
        _required(data, "entries", "state.obligations"), "state.obligations.entries"
    )
    obligations: list[Obligation] = []
    for index, item in enumerate(entries):
        field = f"state.obligations.entries[{index}]"
        entry = _mapping(item, field)
        obligations.append(
            Obligation(
                id=_string(entry, "id", field),
                kind=_string(entry, "kind", field),
                due_tick=Tick(_integer(entry, "due_tick", field)),
                status=ObligationStatus(_string(entry, "status", field)),
            )
        )
    return ObligationsState(
        entries=tuple(obligations),
        sequences=_integer_mapping(data, "sequences", "state.obligations"),
    )


def _decode_chronicle(value: object) -> ChronicleState:
    data = _mapping(value, "state.chronicle")
    entries = _sequence(_required(data, "entries", "state.chronicle"), "state.chronicle.entries")
    chronicle: list[ChronicleEntry] = []
    for index, item in enumerate(entries):
        field = f"state.chronicle.entries[{index}]"
        entry = _mapping(item, field)
        chronicle.append(
            ChronicleEntry(
                tick=Tick(_integer(entry, "tick", field)),
                event_type=_string(entry, "event_type", field),
                summary_key=_string(entry, "summary_key", field),
                data=_scalar_mapping(entry, "data", field),
            )
        )
    return ChronicleState(entries=tuple(chronicle))


def _decode_endgame(value: object) -> EndgameState:
    data = _mapping(value, "state.endgame")
    finished_tick = _optional_integer(data, "finished_tick", "state.endgame")
    reason = _optional_string(data, "reason", "state.endgame")
    return EndgameState(
        status=CampaignStatus(_string(data, "status", "state.endgame")),
        finished_tick=None if finished_tick is None else Tick(finished_tick),
        reason=None if reason is None else EndgameReason(reason),
    )


def decode_state(data: object) -> CampaignState:
    """Rebuild :class:`CampaignState` from its JSON representation."""
    root = _mapping(data, "state")
    try:
        return CampaignState(
            meta=_decode_meta(_required(root, "meta", "state")),
            tick=Tick(_integer(root, "tick", "state")),
            turn=_decode_turn(_required(root, "turn", "state")),
            rng_streams=_decode_rng_streams(_required(root, "rng_streams", "state")),
            world=_decode_world(_required(root, "world", "state")),
            dynasty=_decode_dynasty(_required(root, "dynasty", "state")),
            information=_decode_information(_required(root, "information", "state")),
            obligations=_decode_obligations(_required(root, "obligations", "state")),
            chronicle=_decode_chronicle(_required(root, "chronicle", "state")),
            endgame=_decode_endgame(_required(root, "endgame", "state")),
        )
    except StateDecodeError:
        raise
    except (TypeError, ValueError) as exc:
        raise StateDecodeError(f"state: {exc}") from exc
