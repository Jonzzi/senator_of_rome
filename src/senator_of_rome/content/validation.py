"""Cross-document validation for static content.

Schema validation catches malformed YAML.  This module catches broken
references, impossible geometry and unreachable provinces.  It is intentionally
separate from :mod:`senator_of_rome.content.loader`: loading stays fast, while
``content_lint`` and tests run the expensive checks.
"""

from __future__ import annotations

import string
from collections.abc import Mapping, Sequence
from math import isfinite
from pathlib import Path

from senator_of_rome.content.loader import ContentError
from senator_of_rome.content.schema import (
    ActionDocument,
    ActionSpec,
    BalanceDocument,
    CalendarDocument,
    ClaimTemplateSpec,
    EffectSpec,
    FamilyDocument,
    LawDocument,
    LetterDocument,
    LetterTopicSpec,
    ManifestDocument,
    MapDocument,
    MessageDocument,
    MessageSpec,
    ProvinceSpec,
    QueueMessageEffectSpec,
    ScenarioDocument,
    TraitDocument,
)
from senator_of_rome.core.geometry import (
    approximate_shared_boundary_length,
    convex_polygons_overlap,
    is_convex,
    point_in_polygon,
    polygon_area,
    polygon_self_intersects,
)
from senator_of_rome.core.time import CampaignCalendar

Point = tuple[int, int]
ADJACENCY_TOLERANCE = 1.5
ADJACENCY_THRESHOLD = 6.0
GRID_WIDTH = 1920
GRID_HEIGHT = 1080
START_PROVINCE = "latium"
INDEPENDENT_CONTROLLER = "independent"


def derive_land_adjacency(
    provinces: Mapping[str, Sequence[Point]],
    extra_edges: Sequence[tuple[str, str]] = (),
    *,
    tolerance: float = ADJACENCY_TOLERANCE,
    threshold: float = ADJACENCY_THRESHOLD,
) -> dict[str, set[str]]:
    """Derive symmetric land adjacency from shared polygon boundaries."""
    adjacency: dict[str, set[str]] = {province_id: set() for province_id in provinces}
    ids = sorted(provinces)
    for index, first in enumerate(ids):
        for second in ids[index + 1 :]:
            shared = approximate_shared_boundary_length(
                provinces[first],
                provinces[second],
                tolerance=tolerance,
            )
            if shared >= threshold:
                adjacency[first].add(second)
                adjacency[second].add(first)
    for source, target in extra_edges:
        if source not in adjacency or target not in adjacency:
            raise ValueError(f"land edge references unknown province: {source}-{target}")
        adjacency[source].add(target)
        adjacency[target].add(source)
    return adjacency


def _duplicates(values: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    repeated: set[str] = set()
    for value in values:
        if value in seen:
            repeated.add(value)
        seen.add(value)
    return sorted(repeated)


def _province_polygons(document: MapDocument) -> dict[str, tuple[Point, ...]]:
    return {province.id: province.polygon for province in document.provinces}


def _validate_geometry(document: MapDocument, errors: list[str]) -> None:
    width = document.grid.width
    height = document.grid.height
    for province in document.provinces:
        label = f"province {province.id}"
        polygon = province.polygon
        if len(set(polygon)) != len(polygon):
            errors.append(f"{label}: polygon has duplicate vertices")
        if any(not (0 <= x < width and 0 <= y < height) for x, y in polygon):
            errors.append(f"{label}: polygon leaves the map grid")
        if not isfinite(polygon_area(polygon)) or polygon_area(polygon) <= 0:
            errors.append(f"{label}: polygon has no area")
            continue
        if polygon_self_intersects(polygon):
            errors.append(f"{label}: polygon self-intersects")
        if not is_convex(polygon):
            errors.append(f"{label}: polygon is not convex")
        if not point_in_polygon(province.label_position, polygon):
            errors.append(f"{label}: label_position lies outside the polygon")
        if province.port_position is not None and not point_in_polygon(
            province.port_position, polygon
        ):
            errors.append(f"{label}: port_position lies outside the polygon")

    for index, first in enumerate(document.provinces):
        for second in document.provinces[index + 1 :]:
            if convex_polygons_overlap(first.polygon, second.polygon, tolerance=1.0):
                errors.append(f"provinces {first.id} and {second.id} overlap")


def _validate_references(document: MapDocument, errors: list[str]) -> None:
    proconsulship_ids = {row.id for row in document.proconsulships}
    province_ids = {row.id for row in document.provinces}
    sea_ids = {row.id for row in document.seas}
    route_ids = {row.id for row in document.sea_routes}

    for province in document.provinces:
        if province.proconsulship not in proconsulship_ids:
            errors.append(f"province {province.id}: unknown proconsulship {province.proconsulship}")
        if province.id in province.neighbors:
            errors.append(f"province {province.id}: lists itself as a neighbor")
        for neighbor in province.neighbors:
            if neighbor not in province_ids:
                errors.append(f"province {province.id}: unknown neighbor {neighbor}")

    for sea in document.seas:
        if not (0 <= sea.label_position[0] < document.grid.width):
            errors.append(f"sea {sea.id}: label_position leaves the map grid")
        if not (0 <= sea.label_position[1] < document.grid.height):
            errors.append(f"sea {sea.id}: label_position leaves the map grid")

    seen_pairs: set[frozenset[str]] = set()
    for route in document.sea_routes:
        if route.source not in province_ids or route.target not in province_ids:
            errors.append(f"sea route {route.id}: unknown endpoint")
            continue
        if route.source == route.target:
            errors.append(f"sea route {route.id}: source equals target")
        pair = frozenset({route.source, route.target})
        if pair in seen_pairs:
            errors.append(f"sea route {route.id}: duplicate port pair")
        seen_pairs.add(pair)
        source = next(row for row in document.provinces if row.id == route.source)
        target = next(row for row in document.provinces if row.id == route.target)
        if source.port_position is None or target.port_position is None:
            errors.append(f"sea route {route.id}: endpoint has no port")
        for sea_id in route.seas:
            if sea_id not in sea_ids:
                errors.append(f"sea route {route.id}: unknown sea {sea_id}")

    if len(route_ids) != len(document.sea_routes):
        errors.append("sea route ids must be unique")

    seen_land_pairs: set[frozenset[str]] = set()
    for edge in document.land_edges:
        if edge.source not in province_ids or edge.target not in province_ids:
            errors.append(f"land edge {edge.source}-{edge.target}: unknown endpoint")
            continue
        if edge.source == edge.target:
            errors.append(f"land edge {edge.source}-{edge.target}: source equals target")
        pair = frozenset({edge.source, edge.target})
        if pair in seen_land_pairs:
            errors.append(f"land edge {edge.source}-{edge.target}: duplicate pair")
        seen_land_pairs.add(pair)


def _validate_adjacency(document: MapDocument, errors: list[str]) -> None:
    provinces = _province_polygons(document)
    extra_edges = [(edge.source, edge.target) for edge in document.land_edges]
    try:
        derived = derive_land_adjacency(provinces, extra_edges)
    except ValueError as exc:
        errors.append(str(exc))
        return
    for province in document.provinces:
        declared = set(province.neighbors)
        if declared != derived[province.id]:
            missing = sorted(derived[province.id] - declared)
            extra = sorted(declared - derived[province.id])
            errors.append(
                f"province {province.id}: neighbors mismatch (missing={missing}, extra={extra})"
            )


def _validate_connectivity(document: MapDocument, errors: list[str]) -> None:
    graph: dict[str, set[str]] = {
        province.id: set(province.neighbors) for province in document.provinces
    }
    for route in document.sea_routes:
        if route.source in graph and route.target in graph:
            graph[route.source].add(route.target)
            graph[route.target].add(route.source)
    if START_PROVINCE not in graph:
        errors.append(f"start province {START_PROVINCE} is missing")
        return
    reached = {START_PROVINCE}
    pending = [START_PROVINCE]
    while pending:
        current = pending.pop()
        for neighbor in graph[current]:
            if neighbor not in reached:
                reached.add(neighbor)
                pending.append(neighbor)
    missing = sorted(set(graph) - reached)
    if missing:
        errors.append(f"provinces unreachable by land or sea: {missing}")


def _validate_localization(
    document: MapDocument,
    localization: Mapping[str, str],
    errors: list[str],
) -> None:
    for row in document.proconsulships:
        key = f"proconsulship.{row.id}.name"
        if key not in localization:
            errors.append(f"missing localization key {key}")
    for province in document.provinces:
        key = f"province.{province.id}.name"
        if key not in localization:
            errors.append(f"missing localization key {key}")
    for sea in document.seas:
        key = f"sea.{sea.id}.name"
        if key not in localization:
            errors.append(f"missing localization key {key}")


def validate_map(
    document: MapDocument,
    *,
    expected_grid: tuple[int, int] = (GRID_WIDTH, GRID_HEIGHT),
    localization: Mapping[str, str] | None = None,
) -> None:
    """Raise :class:`ContentError` if the map document is internally broken."""
    errors: list[str] = []
    if (document.grid.width, document.grid.height) != expected_grid:
        errors.append(
            f"map grid must be {expected_grid[0]}x{expected_grid[1]}, "
            f"got {document.grid.width}x{document.grid.height}"
        )
    for label, values in (
        ("proconsulship", [row.id for row in document.proconsulships]),
        ("province", [row.id for row in document.provinces]),
        ("sea", [row.id for row in document.seas]),
        ("sea route", [row.id for row in document.sea_routes]),
    ):
        repeated = _duplicates(values)
        if repeated:
            errors.append(f"duplicate {label} ids: {repeated}")

    _validate_geometry(document, errors)
    _validate_references(document, errors)
    _validate_adjacency(document, errors)
    _validate_connectivity(document, errors)
    if localization is not None:
        _validate_localization(document, localization, errors)

    if errors:
        raise ContentError("map validation failed:\n" + "\n".join(f"- {error}" for error in errors))


def validate_scenario(
    scenario: ScenarioDocument,
    map_document: MapDocument,
    *,
    localization: Mapping[str, str] | None = None,
    calendar: CampaignCalendar | None = None,
) -> None:
    """Raise :class:`ContentError` if a scenario disagrees with the map."""
    errors: list[str] = []
    if calendar is not None and not calendar.contains(scenario.start_tick):
        errors.append(f"scenario start_tick {scenario.start_tick} is outside the campaign calendar")
    power_ids = [power.id for power in scenario.powers]
    repeated_powers = _duplicates(power_ids)
    if repeated_powers:
        errors.append(f"duplicate power ids: {repeated_powers}")
    playable = [power.id for power in scenario.powers if power.playable]
    if len(playable) != 1:
        errors.append(f"exactly one playable power is required, got {playable}")

    province_ids = [row.id for row in scenario.provinces]
    repeated_provinces = _duplicates(province_ids)
    if repeated_provinces:
        errors.append(f"duplicate scenario provinces: {repeated_provinces}")
    map_province_ids = {province.id for province in map_document.provinces}
    missing = sorted(map_province_ids - set(province_ids))
    unknown = sorted(set(province_ids) - map_province_ids)
    if missing:
        errors.append(f"scenario does not cover provinces: {missing}")
    if unknown:
        errors.append(f"scenario references unknown provinces: {unknown}")

    known_controllers = set(power_ids) | {INDEPENDENT_CONTROLLER}
    for row in scenario.provinces:
        if row.controller not in known_controllers:
            errors.append(f"province {row.id}: unknown controller {row.controller}")

    if localization is not None:
        for power in scenario.powers:
            key = f"power.{power.id}.name"
            if key not in localization:
                errors.append(f"missing localization key {key}")
        if INDEPENDENT_CONTROLLER in {row.controller for row in scenario.provinces}:
            key = f"controller.{INDEPENDENT_CONTROLLER}.name"
            if key not in localization:
                errors.append(f"missing localization key {key}")

    if errors:
        raise ContentError(
            "scenario validation failed:\n" + "\n".join(f"- {error}" for error in errors)
        )


def validate_manifest(document: ManifestDocument, root: Path) -> None:
    """Raise :class:`ContentError` if a manifest file is missing or unsafe."""
    errors: list[str] = []
    root = root.resolve()
    for relative in document.files:
        path = (root / relative).resolve()
        if root not in path.parents and path != root:
            errors.append(f"manifest path escapes the content root: {relative}")
            continue
        if not path.is_file():
            errors.append(f"manifest file is missing: {relative}")
    if errors:
        raise ContentError(
            "manifest validation failed:\n" + "\n".join(f"- {error}" for error in errors)
        )


def validate_calendar(
    document: CalendarDocument,
    *,
    localization: Mapping[str, str] | None = None,
) -> None:
    """Raise :class:`ContentError` if the calendar document is inconsistent."""
    errors: list[str] = []
    month_ids = [month.id for month in document.months]
    repeated = _duplicates(month_ids)
    if repeated:
        errors.append(f"duplicate calendar month ids: {repeated}")
    if len(document.months) != 12:
        errors.append(f"calendar must have 12 months, got {len(document.months)}")

    calendar = CampaignCalendar(start_year=document.start_year, year_count=document.year_count)
    try:
        first = calendar.to_date(0)
        last = calendar.to_date(calendar.last_tick)
    except ValueError as exc:
        errors.append(f"calendar horizon is invalid: {exc}")
    else:
        if first.historical_year != document.start_year:
            errors.append("calendar first date does not match start_year")
        if last.absolute_tick != calendar.last_tick:
            errors.append("calendar last date does not round-trip")
        if localization is not None:
            for month in document.months:
                key = f"calendar.month.{month.id}.name"
                if key not in localization:
                    errors.append(f"missing localization key {key}")
            for key in ("calendar.era.bc", "calendar.era.ad"):
                if key not in localization:
                    errors.append(f"missing localization key {key}")

    if errors:
        raise ContentError(
            "calendar validation failed:\n" + "\n".join(f"- {error}" for error in errors)
        )


def validate_balance(document: BalanceDocument) -> None:
    """Raise :class:`ContentError` if balance coefficients are unusable."""
    errors: list[str] = []
    if document.turn.default_life_stage not in {"childhood", "cursus", "full"}:
        errors.append("unknown default life stage")
    if errors:
        raise ContentError(
            "balance validation failed:\n" + "\n".join(f"- {error}" for error in errors)
        )


def _format_fields(template: str, *, where: str, errors: list[str]) -> set[str]:
    fields: set[str] = set()
    try:
        parsed = string.Formatter().parse(template)
        for _, field_name, _, _ in parsed:
            if field_name is None:
                continue
            if not field_name.isidentifier():
                errors.append(f"{where}: unsupported placeholder {field_name!r}")
                continue
            fields.add(field_name)
    except ValueError as exc:
        errors.append(f"{where}: invalid format string: {exc}")
    return fields


def _validate_claim(
    claim: ClaimTemplateSpec,
    *,
    where: str,
    localization: Mapping[str, str],
    errors: list[str],
) -> None:
    if claim.statement_key not in localization:
        errors.append(f"{where}: missing localization key {claim.statement_key}")
        return
    fields = _format_fields(
        localization[claim.statement_key],
        where=f"localization key {claim.statement_key}",
        errors=errors,
    )
    unknown = sorted(fields - set(claim.data))
    if unknown:
        errors.append(f"{where}: text placeholders {unknown} are missing from claim data")


def _validate_effects(
    effects: Sequence[EffectSpec],
    *,
    where: str,
    message_ids: set[str],
    errors: list[str],
) -> None:
    for index, effect in enumerate(effects):
        if not isinstance(effect, QueueMessageEffectSpec):
            continue
        if effect.message_id not in message_ids:
            errors.append(f"{where}.effects[{index}]: unknown message {effect.message_id!r}")
        if effect.recipient != "player":
            errors.append(
                f"{where}.effects[{index}]: recipient {effect.recipient!r} is not supported yet"
            )


def _validate_message(
    message: MessageSpec,
    *,
    message_ids: set[str],
    localization: Mapping[str, str],
    errors: list[str],
) -> None:
    where = f"message {message.id}"
    _validate_claim(
        message.claim,
        where=where,
        localization=localization,
        errors=errors,
    )
    for key in (
        f"message_category.{message.category}.name",
        f"channel.{message.channel}.name",
    ):
        if key not in localization:
            errors.append(f"{where}: missing localization key {key}")
    if message.sender is not None:
        key = f"correspondent.{message.sender}.name"
        if key not in localization:
            errors.append(f"{where}: missing localization key {key}")
    for reply in message.replies:
        key = f"message.{message.id}.reply.{reply.id}"
        if key not in localization:
            errors.append(f"{where}: missing localization key {key}")
        _validate_effects(
            reply.effects,
            where=f"{where}.reply {reply.id}",
            message_ids=message_ids,
            errors=errors,
        )


def _validate_action(
    action: ActionSpec,
    *,
    message_ids: set[str],
    localization: Mapping[str, str],
    errors: list[str],
) -> None:
    where = f"action {action.id}"
    for suffix in ("name", "description"):
        key = f"action.{action.id}.{suffix}"
        if key not in localization:
            errors.append(f"{where}: missing localization key {key}")
    _validate_effects(
        action.effects,
        where=where,
        message_ids=message_ids,
        errors=errors,
    )


def _validate_letter(
    topic: LetterTopicSpec,
    *,
    message_ids: set[str],
    localization: Mapping[str, str],
    errors: list[str],
) -> None:
    where = f"letter topic {topic.id}"
    for suffix in ("name", "description"):
        key = f"letter_topic.{topic.id}.{suffix}"
        if key not in localization:
            errors.append(f"{where}: missing localization key {key}")
    key = f"correspondent.{topic.recipient}.name"
    if key not in localization:
        errors.append(f"{where}: missing localization key {key}")
    if topic.reply_message not in message_ids:
        errors.append(f"{where}: unknown reply message {topic.reply_message!r}")


def validate_information(
    messages: MessageDocument,
    actions: ActionDocument,
    letters: LetterDocument,
    *,
    balance: BalanceDocument,
    localization: Mapping[str, str],
) -> None:
    """Raise :class:`ContentError` if the information content is inconsistent."""
    errors: list[str] = []
    message_ids = {message.id for message in messages.messages}
    for message in messages.messages:
        _validate_message(
            message,
            message_ids=message_ids,
            localization=localization,
            errors=errors,
        )
    for action in actions.actions:
        _validate_action(
            action,
            message_ids=message_ids,
            localization=localization,
            errors=errors,
        )
    for topic in letters.topics:
        _validate_letter(
            topic,
            message_ids=message_ids,
            localization=localization,
            errors=errors,
        )
    information = balance.information
    if information.quantity_high_min <= information.quantity_low_max:
        errors.append("information quantity thresholds must be ordered")
    if errors:
        raise ContentError(
            "information validation failed:\n" + "\n".join(f"- {error}" for error in errors)
        )


def _validate_parent_cycle(
    member_id: str,
    parents: Mapping[str, tuple[str | None, str | None]],
    *,
    dynasty_id: str,
    errors: list[str],
) -> None:
    seen: set[str] = set()
    current: str | None = member_id
    while current is not None:
        if current in seen:
            errors.append(f"dynasty {dynasty_id}: parent cycle involving {current!r}")
            return
        seen.add(current)
        father, mother = parents.get(current, (None, None))
        current = father if father is not None else mother


def validate_dynasties(
    families: FamilyDocument,
    traits: TraitDocument,
    laws: LawDocument,
    *,
    start_year: int,
    localization: Mapping[str, str] | None = None,
) -> None:
    """Raise :class:`ContentError` if family content is unusable.

    Only the succession law implemented by this increment is accepted. Every
    authored tree must be connected, acyclic and consistent with the campaign
    start year.
    """
    errors: list[str] = []
    trait_ids = {trait.id for trait in traits.traits}
    laws_by_id = {law.id: law for law in laws.laws}
    all_character_ids: set[str] = set()

    for dynasty in families.dynasties:
        where = f"dynasty {dynasty.id}"
        law = laws_by_id.get(dynasty.succession_law)
        if law is None:
            errors.append(f"{where}: unknown succession law {dynasty.succession_law!r}")
        elif law.kind != "succession":
            errors.append(f"{where}: law {law.id!r} is not a succession law")
        elif law.id != "agnatic_primogeniture":
            errors.append(
                f"{where}: succession law {law.id!r} is not implemented by the dynasty domain"
            )

        member_ids = {member.id for member in dynasty.members}
        for member_id in member_ids & all_character_ids:
            errors.append(f"{where}: character id {member_id!r} is reused across dynasties")
        all_character_ids.update(member_ids)

        males = 0
        for member in dynasty.members:
            member_where = f"{where}, character {member.id}"
            if member.birth_year >= start_year:
                errors.append(
                    f"{member_where}: birth year {member.birth_year} must precede the "
                    f"campaign start {start_year}"
                )
            if member.sex == "male":
                males += 1
            for parent_name in ("father", "mother"):
                parent_id = getattr(member, parent_name)
                if parent_id is None:
                    continue
                if parent_id not in member_ids:
                    errors.append(f"{member_where}: unknown {parent_name} {parent_id!r}")
                elif parent_id == member.id:
                    errors.append(f"{member_where}: cannot be their own parent")
            for trait_id in member.traits:
                if trait_id not in trait_ids:
                    errors.append(f"{member_where}: unknown trait {trait_id!r}")
            if localization is not None:
                key = f"character.{member.id}.name"
                if key not in localization:
                    errors.append(f"missing localization key {key}")
                for trait_id in member.traits:
                    trait_key = f"trait.{trait_id}.name"
                    if trait_key not in localization:
                        errors.append(f"missing localization key {trait_key}")

            if member.father is not None:
                father = next(
                    (item for item in dynasty.members if item.id == member.father),
                    None,
                )
                if father is not None and father.sex != "male":
                    errors.append(f"{member_where}: father must be male")
            if member.mother is not None:
                mother = next(
                    (item for item in dynasty.members if item.id == member.mother),
                    None,
                )
                if mother is not None and mother.sex != "female":
                    errors.append(f"{member_where}: mother must be female")

        if males == 0:
            errors.append(f"{where}: dynasty has no male members under agnatic succession")

        parents = {member.id: (member.father, member.mother) for member in dynasty.members}
        for member in dynasty.members:
            _validate_parent_cycle(member.id, parents, dynasty_id=dynasty.id, errors=errors)

        if localization is not None:
            key = f"gens.{dynasty.id}.name"
            if key not in localization:
                errors.append(f"missing localization key {key}")

    if localization is not None:
        for trait in traits.traits:
            key = f"trait.{trait.id}.name"
            if key not in localization:
                errors.append(f"missing localization key {key}")
        for law in laws.laws:
            for suffix in ("name", "description"):
                key = f"law.{law.id}.{suffix}"
                if key not in localization:
                    errors.append(f"missing localization key {key}")

    if errors:
        raise ContentError(
            "dynasty validation failed:\n" + "\n".join(f"- {error}" for error in errors)
        )


def province_by_id(document: MapDocument, province_id: str) -> ProvinceSpec:
    """Return a province or raise a content error."""
    for province in document.provinces:
        if province.id == province_id:
            return province
    raise ContentError(f"unknown province {province_id}")
