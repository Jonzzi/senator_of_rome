"""Encode and decode campaign state without duplicating domain models."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from senator_of_rome.core.ids import CampaignId, CharacterId, GensId, ScenarioId
from senator_of_rome.core.rng import RngStreamState
from senator_of_rome.core.serialization import to_jsonable
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.campaign.meta import CampaignMeta
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.dynasty.life_stage import LifeStage
from senator_of_rome.domain.dynasty.state import DynastyState, PlayerState
from senator_of_rome.domain.endgame.chronicle import ChronicleEntry, ChronicleState
from senator_of_rome.domain.endgame.state import CampaignStatus, EndgameState
from senator_of_rome.domain.information.state import InformationState, KnowledgeState
from senator_of_rome.domain.obligations.state import (
    Obligation,
    ObligationsState,
    ObligationStatus,
)
from senator_of_rome.domain.time.turn import Phase, TurnState
from senator_of_rome.domain.world.state import WorldState


class StateDecodeError(ValueError):
    """Raised when saved state JSON cannot be rebuilt into domain objects."""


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


def _decode_dynasty(value: object) -> DynastyState:
    data = _mapping(value, "state.dynasty")
    player_data = _mapping(_required(data, "player", "state.dynasty"), "state.dynasty.player")
    gens_id = _optional_string(player_data, "gens_id", "state.dynasty.player")
    character_id = _optional_string(player_data, "character_id", "state.dynasty.player")
    return DynastyState(
        player=PlayerState(
            actor_id=_string(player_data, "actor_id", "state.dynasty.player"),
            gens_id=None if gens_id is None else GensId(gens_id),
            character_id=None if character_id is None else CharacterId(character_id),
            life_stage=LifeStage(_string(player_data, "life_stage", "state.dynasty.player")),
        )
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
    return InformationState(knowledge=knowledge)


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
    return ObligationsState(entries=tuple(obligations))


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
            )
        )
    return ChronicleState(entries=tuple(chronicle))


def _decode_endgame(value: object) -> EndgameState:
    data = _mapping(value, "state.endgame")
    finished_tick = _optional_integer(data, "finished_tick", "state.endgame")
    return EndgameState(
        status=CampaignStatus(_string(data, "status", "state.endgame")),
        finished_tick=None if finished_tick is None else Tick(finished_tick),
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
