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
from types import MappingProxyType

from senator_of_rome.content.loader import ContentError
from senator_of_rome.content.schema import (
    ActionDocument,
    ActionSpec,
    BalanceDocument,
    CalendarDocument,
    ClaimTemplateSpec,
    CreateFactEffectSpec,
    CreateObligationEffectSpec,
    EffectSpec,
    FamilyDocument,
    LawDocument,
    LetterDocument,
    LetterTopicSpec,
    ManifestDocument,
    MapDocument,
    MessageDocument,
    MessageSpec,
    NamesDocument,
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

CANONICAL_CORRESPONDENTS = frozenset(
    {
        "senate_secretary",
        "provincial_governor",
        "estate_steward",
        "family_kinsman",
        "legion_legate",
        "priest_college",
        "foreign_envoy",
        "creditor",
        "political_ally",
        "political_rival",
        "rumor_monger",
        "wife",
        "son",
        "friend",
        "client",
        "senator",
    }
)

CANONICAL_INCOMING_CATEGORIES: Mapping[str, str] = MappingProxyType(
    {
        "senate_summons": "official",
        "law_notice": "official",
        "office_appointment": "official",
        "election_report": "official",
        "province_money_request": "administrative",
        "colleague_denunciation": "administrative",
        "battle_victory_report": "military",
        "battle_defeat_report": "military",
        "wife_request": "personal",
        "friend_debt_plea": "personal",
        "marriage_proposal": "personal",
        "condolence_letter": "personal",
        "steward_report": "economic",
        "debt_report": "economic",
        "omen_report": "religious",
        "law_support_request": "political",
        "political_threat": "political",
        "ally_plea": "external",
        "scandal_rumor": "rumor",
        "slave_revolt": "urgent",
    }
)

CANONICAL_REPLY_LETTERS: Mapping[str, str] = MappingProxyType(
    {
        "reply_from_wife": "wife",
        "reply_from_son": "son",
        "reply_from_friend": "friend",
        "reply_from_client": "client",
        "reply_from_senator": "senator",
        "reply_from_governor": "provincial_governor",
        "reply_about_harvest": "estate_steward",
        "reply_about_senate": "senator",
        "reply_about_loan": "creditor",
        "reply_about_marriage": "family_kinsman",
    }
)

CANONICAL_SYSTEM_NOTICES: Mapping[str, str] = MappingProxyType(
    {
        "kin_death_notice": "estate_steward",
        "rivalry_notice": "estate_steward",
    }
)

CANONICAL_LETTER_TOPICS: Mapping[str, tuple[str, str, int]] = MappingProxyType(
    {
        "letter_to_wife": ("wife", "reply_from_wife", 1),
        "letter_to_son": ("son", "reply_from_son", 1),
        "letter_to_friend": ("friend", "reply_from_friend", 1),
        "letter_to_client": ("client", "reply_from_client", 1),
        "letter_to_senator": ("senator", "reply_from_senator", 2),
        "letter_to_governor": ("provincial_governor", "reply_from_governor", 2),
        "ask_about_harvest": ("estate_steward", "reply_about_harvest", 1),
        "ask_about_senate": ("senator", "reply_about_senate", 2),
        "request_loan": ("creditor", "reply_about_loan", 2),
        "propose_marriage": ("family_kinsman", "reply_about_marriage", 2),
    }
)

CANONICAL_ACTIONS: Mapping[str, tuple[str, str]] = MappingProxyType(
    {
        "family_time": ("personal", "family_time_spent"),
        "consult_rumors": ("personal", "rumors_consulted"),
        "visit_archive": ("personal", "archive_visited"),
        "public_sacrifice": ("personal", "public_sacrifice_made"),
        "inspect_estate": ("economy", "estate_inspected"),
    }
)

_CANONICAL_MESSAGE_FACTS = frozenset(
    {
        "senate_session_called",
        "law_passed",
        "office_appointment_made",
        "election_held",
        "province_harvest_failed",
        "province_funds_missing",
        "battle_won",
        "battle_lost",
        "friend_in_debt",
        "marriage_offer_made",
        "harvest_sold",
        "debt_due",
        "omen_seen",
        "law_debate_scheduled",
        "political_threat_issued",
        "ally_under_attack",
        "wife_private_meeting",
        "slaves_revolted",
    }
)

_CANONICAL_REPLY_FACTS = frozenset(
    {
        "senate_attendance_promised",
        "senate_excuse",
        "senate_absence",
        "law_acknowledged",
        "law_protest",
        "law_ignored",
        "office_accepted",
        "office_declined",
        "office_terms_requested",
        "election_congratulation",
        "election_investigation",
        "province_money_sent",
        "province_money_refused",
        "province_investigation",
        "denunciation_investigation",
        "denunciation_confrontation",
        "denunciation_buried",
        "triumph_requested",
        "legion_rewarded",
        "victory_report_requested",
        "reinforcements_promised",
        "retreat_ordered",
        "defeat_explanation_requested",
        "family_visit",
        "gift_sent",
        "family_refusal",
        "loan_given",
        "partial_loan",
        "friend_debt_refused",
        "marriage_considered",
        "marriage_terms_requested",
        "marriage_refused",
        "condolence_invitation",
        "condolence_ignored",
        "steward_praised",
        "estate_audit_ordered",
        "steward_details_requested",
        "debt_paid",
        "debt_negotiation_started",
        "debt_default",
        "augur_consulted",
        "public_sacrifice_made",
        "omen_dismissed",
        "law_bargain",
        "law_terms_requested",
        "law_support_refused",
        "threat_defied",
        "threat_yielded",
        "mediation_sought",
        "ally_help_promised",
        "ally_delayed",
        "ally_refused",
        "scandal_denied",
        "scandal_investigation_started",
        "scandal_ignored",
        "revolt_suppression_ordered",
        "revolt_negotiation",
        "revolt_ignored",
    }
)

_CANONICAL_ACTION_FACTS = frozenset(
    {
        "family_time_spent",
        "rumors_consulted",
        "archive_visited",
        "estate_inspected",
    }
)

_CANONICAL_SYSTEM_FACTS = frozenset(
    {
        "letter_sent",
        "character_died",
        "succession",
        "rivalry",
        "obligation_expired",
        "obligation_fulfilled",
    }
)

CANONICAL_FACT_KINDS = (
    _CANONICAL_MESSAGE_FACTS
    | _CANONICAL_REPLY_FACTS
    | _CANONICAL_ACTION_FACTS
    | _CANONICAL_SYSTEM_FACTS
)

CANONICAL_OBLIGATION_KINDS = frozenset(
    {
        "attend_senate",
        "take_office",
        "send_province_money",
        "reward_legion",
        "send_reinforcements",
        "pay_friend_debt",
        "marriage_negotiation",
        "thank_condolence",
        "debt_negotiation",
        "public_sacrifice",
        "support_law",
        "threat_negotiation",
        "send_ally_help",
        "suppress_revolt",
        "investigate_province",
        "investigate_denunciation",
        "explain_defeat",
        "estate_audit",
        "scandal_investigation",
    }
)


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
    messages: MessageDocument | None = None,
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

    if messages is not None:
        known_messages = {message.id for message in messages.messages}
        for item in scenario.start_messages:
            if item.message not in known_messages:
                errors.append(f"scenario start message references unknown message {item.message!r}")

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
    if document.obligations.complete_cost_ap < 0:
        errors.append("obligations.complete_cost_ap must be non-negative")
    for name, minimum, maximum in (
        ("fama", 0, 100),
        ("pietas", 0, 100),
        ("reputation", -100, 100),
    ):
        thresholds = getattr(document.scales, name)
        if len(thresholds) != 4:
            errors.append(f"scales.{name} must have exactly four thresholds")
            continue
        if any(not minimum <= threshold <= maximum for threshold in thresholds):
            errors.append(f"scales.{name} thresholds must be in {minimum}..{maximum}")
        if any(first >= second for first, second in zip(thresholds, thresholds[1:], strict=False)):
            errors.append(f"scales.{name} thresholds must be strictly increasing")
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
    localization: Mapping[str, str],
    errors: list[str],
) -> None:
    for index, effect in enumerate(effects):
        if isinstance(effect, CreateObligationEffectSpec):
            key = f"obligation.kind.{effect.kind}"
            if key not in localization:
                errors.append(f"{where}.effects[{index}]: missing localization key {key}")
            continue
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
            localization=localization,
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
    for key in (
        f"action.{action.id}.name",
        f"action.{action.id}.description",
        f"ui.action.{action.id}.result",
        f"chronicle.action.{action.id}",
    ):
        if key not in localization:
            errors.append(f"{where}: missing localization key {key}")
    _validate_effects(
        action.effects,
        where=where,
        message_ids=message_ids,
        localization=localization,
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


def validate_wave0_information(
    messages: MessageDocument,
    actions: ActionDocument,
    letters: LetterDocument,
    *,
    localization: Mapping[str, str],
) -> None:
    """Raise :class:`ContentError` unless the canonical information pack matches.

    The generic :func:`validate_information` checks references and placeholders.
    This check pins the Wave 0 slice itself: 32 messages (20 incoming, 10 reply
    letters, 2 system notices), 10 letter topics and 5 actions, all canonical
    facts and obligations, and no ``test_*`` placeholders.
    """
    errors: list[str] = []
    messages_by_id = {message.id: message for message in messages.messages}
    if len(messages_by_id) != len(messages.messages):
        errors.append("message ids must be unique")

    expected_message_ids = (
        set(CANONICAL_INCOMING_CATEGORIES)
        | set(CANONICAL_REPLY_LETTERS)
        | set(CANONICAL_SYSTEM_NOTICES)
    )
    missing = sorted(expected_message_ids - set(messages_by_id))
    extra = sorted(set(messages_by_id) - expected_message_ids)
    if missing:
        errors.append(f"missing canonical messages: {missing}")
    if extra:
        errors.append(f"unexpected messages in the canonical pack: {extra}")

    for message in messages.messages:
        where = f"message {message.id}"
        if message.id.startswith("test_"):
            errors.append(f"{where}: test_* ids are forbidden in canonical content")
        text_key = f"message.{message.id}.text"
        if text_key not in localization:
            errors.append(f"{where}: missing localization key {text_key}")
        if message.claim.statement_key != text_key:
            errors.append(f"{where}: statement_key must be {text_key}")
        if message.sender is None:
            errors.append(f"{where}: sender is required")
        elif message.sender not in CANONICAL_CORRESPONDENTS:
            errors.append(f"{where}: unknown correspondent {message.sender!r}")
        if (
            message.claim.fact_kind is not None
            and message.claim.fact_kind not in CANONICAL_FACT_KINDS
        ):
            errors.append(f"{where}: unknown fact kind {message.claim.fact_kind!r}")
        for reply in message.replies:
            reply_where = f"{where}.reply {reply.id}"
            reply_key = f"message.{message.id}.reply.{reply.id}"
            if reply_key not in localization:
                errors.append(f"{reply_where}: missing localization key {reply_key}")
            fact_effects = [
                effect for effect in reply.effects if isinstance(effect, CreateFactEffectSpec)
            ]
            if len(fact_effects) > 1:
                errors.append(f"{reply_where}: a reply may create at most one fact")
            for effect in reply.effects:
                if isinstance(effect, CreateFactEffectSpec):
                    if effect.kind not in CANONICAL_FACT_KINDS:
                        errors.append(f"{reply_where}: unknown fact kind {effect.kind!r}")
                elif isinstance(effect, CreateObligationEffectSpec):
                    if effect.kind not in CANONICAL_OBLIGATION_KINDS:
                        errors.append(f"{reply_where}: unknown obligation {effect.kind!r}")
                    if effect.due_in_ticks < 1:
                        errors.append(f"{reply_where}: obligation delay must be at least one tick")

    fact_free_incoming = {"wife_request", "condolence_letter"}
    reply_count = 0
    fact_reply_count = 0
    for message_id, category in CANONICAL_INCOMING_CATEGORIES.items():
        incoming_message = messages_by_id.get(message_id)
        if incoming_message is None:
            continue
        where = f"message {message_id}"
        if incoming_message.category != category:
            errors.append(
                f"{where}: expected category {category!r}, got {incoming_message.category!r}"
            )
        if len(incoming_message.replies) != 3:
            errors.append(f"{where}: expected exactly 3 reply options")
        reply_count += len(incoming_message.replies)
        if message_id in fact_free_incoming:
            if incoming_message.claim.fact_kind is not None:
                errors.append(f"{where}: this personal letter must not create an objective fact")
        elif incoming_message.claim.fact_kind is None:
            errors.append(f"{where}: an objective fact kind is required")
        for reply in incoming_message.replies:
            if any(isinstance(effect, CreateFactEffectSpec) for effect in reply.effects):
                fact_reply_count += 1
    if reply_count != 60:
        errors.append(f"expected 60 incoming reply options, got {reply_count}")
    if fact_reply_count != 58:
        errors.append(f"expected 58 replies that create a fact, got {fact_reply_count}")

    for message_id, sender in CANONICAL_REPLY_LETTERS.items():
        reply_letter = messages_by_id.get(message_id)
        if reply_letter is None:
            continue
        where = f"message {message_id}"
        if reply_letter.delivery != "letter":
            errors.append(f"{where}: a reply letter must be delivered as a letter")
        if reply_letter.replies:
            errors.append(f"{where}: a reply letter must not have further replies")
        if reply_letter.sender != sender:
            errors.append(f"{where}: expected sender {sender!r}, got {reply_letter.sender!r}")

    for message_id, sender in CANONICAL_SYSTEM_NOTICES.items():
        system_notice = messages_by_id.get(message_id)
        if system_notice is None:
            continue
        where = f"message {message_id}"
        if system_notice.delivery != "letter":
            errors.append(f"{where}: a system notice must be delivered as a letter")
        if system_notice.sender != sender:
            errors.append(f"{where}: expected sender {sender!r}, got {system_notice.sender!r}")

    for correspondent in sorted(CANONICAL_CORRESPONDENTS):
        key = f"correspondent.{correspondent}.name"
        if key not in localization:
            errors.append(f"missing localization key {key}")

    topics_by_id = {topic.id: topic for topic in letters.topics}
    if len(topics_by_id) != len(letters.topics):
        errors.append("letter topic ids must be unique")
    expected_topic_ids = set(CANONICAL_LETTER_TOPICS)
    missing_topics = sorted(expected_topic_ids - set(topics_by_id))
    extra_topics = sorted(set(topics_by_id) - expected_topic_ids)
    if missing_topics:
        errors.append(f"missing canonical letter topics: {missing_topics}")
    if extra_topics:
        errors.append(f"unexpected letter topics in the canonical pack: {extra_topics}")
    for topic in letters.topics:
        where = f"letter topic {topic.id}"
        if topic.id.startswith("test_"):
            errors.append(f"{where}: test_* ids are forbidden in canonical content")
        expected = CANONICAL_LETTER_TOPICS.get(topic.id)
        if expected is None:
            continue
        recipient, reply_message, delay = expected
        if topic.recipient != recipient:
            errors.append(f"{where}: expected recipient {recipient!r}, got {topic.recipient!r}")
        if topic.reply_message != reply_message:
            errors.append(f"{where}: expected reply {reply_message!r}, got {topic.reply_message!r}")
        if topic.reply_delay_ticks != delay or topic.reply_delay_ticks < 1:
            errors.append(f"{where}: expected reply delay {delay} ticks")
        if topic.cost_ap != 1:
            errors.append(f"{where}: expected a cost of one AP")
        topic_reply = messages_by_id.get(reply_message)
        if topic_reply is not None and topic_reply.sender != recipient:
            errors.append(
                f"{where}: reply sender {topic_reply.sender!r} does not match recipient {recipient!r}"
            )
        for suffix in ("name", "description"):
            key = f"letter_topic.{topic.id}.{suffix}"
            if key not in localization:
                errors.append(f"{where}: missing localization key {key}")

    actions_by_id = {action.id: action for action in actions.actions}
    if len(actions_by_id) != len(actions.actions):
        errors.append("action ids must be unique")
    expected_action_ids = set(CANONICAL_ACTIONS)
    missing_actions = sorted(expected_action_ids - set(actions_by_id))
    extra_actions = sorted(set(actions_by_id) - expected_action_ids)
    if missing_actions:
        errors.append(f"missing canonical actions: {missing_actions}")
    if extra_actions:
        errors.append(f"unexpected actions in the canonical pack: {extra_actions}")
    for action in actions.actions:
        where = f"action {action.id}"
        if action.id.startswith("test_"):
            errors.append(f"{where}: test_* ids are forbidden in canonical content")
        expected_action = CANONICAL_ACTIONS.get(action.id)
        if expected_action is None:
            continue
        phase, fact_kind = expected_action
        if action.phase != phase:
            errors.append(f"{where}: expected phase {phase!r}, got {action.phase!r}")
        if action.cost_ap != 1:
            errors.append(f"{where}: expected a cost of one AP")
        if len(action.effects) != 1:
            errors.append(f"{where}: expected exactly one effect")
            continue
        effect = action.effects[0]
        if not isinstance(effect, CreateFactEffectSpec) or effect.kind != fact_kind:
            errors.append(f"{where}: expected a single create_fact {fact_kind!r} effect")
        for suffix in ("name", "description"):
            key = f"action.{action.id}.{suffix}"
            if key not in localization:
                errors.append(f"{where}: missing localization key {key}")

    if errors:
        raise ContentError(
            "wave 0 information validation failed:\n" + "\n".join(f"- {error}" for error in errors)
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
    start year. The exact Wave 0 roster shape is checked separately by
    :func:`validate_wave0_roster` so mechanics fixtures may use a richer tree.
    """
    errors: list[str] = []
    trait_by_id = {trait.id: trait for trait in traits.traits}
    laws_by_id = {law.id: law for law in laws.laws}
    all_character_ids: set[str] = set()
    dynasties_by_id = {dynasty.id: dynasty for dynasty in families.dynasties}
    gens_ids = set(dynasties_by_id)

    if len(dynasties_by_id) != len(families.dynasties):
        errors.append("dynasty ids must be unique")

    for trait in traits.traits:
        if trait.id in trait.conflicts:
            errors.append(f"trait {trait.id!r} conflicts with itself")
        for other_id in trait.conflicts:
            other = trait_by_id.get(other_id)
            if other is None:
                errors.append(f"trait {trait.id!r}: unknown conflict {other_id!r}")
            elif trait.id not in other.conflicts:
                errors.append(f"trait {trait.id!r}: conflict with {other_id!r} is not symmetric")

    for dynasty in families.dynasties:
        for other_id in sorted(gens_ids - {dynasty.id}):
            if other_id not in dynasty.relations:
                errors.append(f"dynasty {dynasty.id}: missing relation with {other_id!r}")
                continue
            related = dynasties_by_id[other_id]
            reverse = related.relations.get(dynasty.id)
            if reverse != dynasty.relations[other_id]:
                errors.append(f"dynasty {dynasty.id}: relation with {other_id!r} is not symmetric")
        for other_id in sorted(set(dynasty.relations) - gens_ids):
            errors.append(f"dynasty {dynasty.id}: unknown related gens {other_id!r}")

    for dynasty in families.dynasties:
        where = f"dynasty {dynasty.id}"
        if dynasty.id not in gens_ids:
            errors.append(f"{where}: unknown gens id")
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
        members_by_id = {member.id: member for member in dynasty.members}
        for member_id in member_ids & all_character_ids:
            errors.append(f"{where}: character id {member_id!r} is reused across dynasties")
        all_character_ids.update(member_ids)

        heads = [member.id for member in dynasty.members if member.head_of_gens]
        if len(heads) != 1:
            errors.append(f"{where}: expected exactly one head of gens, got {len(heads)}")
        elif members_by_id[heads[0]].sex != "male":
            errors.append(f"{where}: head of gens {heads[0]!r} must be male")

        for member in dynasty.members:
            member_where = f"{where}, character {member.id}"
            if member.birth_year >= start_year:
                errors.append(
                    f"{member_where}: birth year {member.birth_year} must precede the "
                    f"campaign start {start_year}"
                )
            if member.status is None:
                errors.append(f"{member_where}: status is required")
            else:
                if member.status in ("wife", "widow", "daughter") and member.sex != "female":
                    errors.append(f"{member_where}: status {member.status!r} requires a female")
                if member.status in ("senator", "equestrian") and member.sex != "male":
                    errors.append(f"{member_where}: status {member.status!r} requires a male")
            if member.id == dynasty.start_character and member.sex != "male":
                errors.append(f"{member_where}: start character must be male")

            for parent_name in ("father", "mother"):
                parent_id = getattr(member, parent_name)
                if parent_id is None:
                    continue
                parent = members_by_id.get(parent_id)
                if parent is None:
                    errors.append(f"{member_where}: unknown {parent_name} {parent_id!r}")
                else:
                    expected_sex = "male" if parent_name == "father" else "female"
                    if parent.sex != expected_sex:
                        errors.append(f"{member_where}: {parent_name} must be {expected_sex}")
                    if member.birth_year - parent.birth_year < 13:
                        errors.append(f"{member_where}: {parent_name} was younger than 13 at birth")

            for trait_id in member.traits:
                if trait_id not in trait_by_id:
                    errors.append(f"{member_where}: unknown trait {trait_id!r}")
            for index, first in enumerate(member.traits):
                for second in member.traits[index + 1 :]:
                    first_trait = trait_by_id.get(first)
                    if first_trait is not None and second in first_trait.conflicts:
                        errors.append(
                            f"{member_where}: conflicting traits {first!r} and {second!r}"
                        )

            spouse = members_by_id.get(member.spouse) if member.spouse else None
            if member.spouse is not None:
                if spouse is None:
                    errors.append(f"{member_where}: unknown spouse {member.spouse!r}")
                else:
                    if spouse.spouse != member.id:
                        errors.append(f"{member_where}: spouse link is not mutual")
                    if spouse.sex == member.sex:
                        errors.append(f"{member_where}: spouse must be of the opposite sex")

            if member.natal_gens is not None:
                if member.natal_gens not in gens_ids:
                    errors.append(f"{member_where}: unknown natal gens {member.natal_gens!r}")
                if member.natal_gens == dynasty.id:
                    errors.append(f"{member_where}: natal gens must differ from the gens")
            if member.status == "wife":
                if member.natal_gens is None:
                    errors.append(f"{member_where}: wife requires a natal gens")
                if member.spouse is None:
                    errors.append(f"{member_where}: wife requires a spouse")
            elif member.status == "widow":
                if member.natal_gens is None:
                    errors.append(f"{member_where}: widow requires a natal gens")
            elif member.natal_gens is not None and member.natal_gens != dynasty.id:
                errors.append(f"{member_where}: only wives may have a foreign natal gens")

            offices = list(member.former_offices)
            if member.office is not None:
                offices.append(member.office)
            if len(set(offices)) != len(offices):
                errors.append(f"{member_where}: an office is listed twice")
            if localization is not None:
                key = f"character.{member.id}.name"
                if key not in localization:
                    errors.append(f"missing localization key {key}")
                if member.status is not None:
                    status_key = f"character.status.{member.status}"
                    if status_key not in localization:
                        errors.append(f"missing localization key {status_key}")
                for trait_id in member.traits:
                    for suffix in ("name", "description"):
                        trait_key = f"trait.{trait_id}.{suffix}"
                        if trait_key not in localization:
                            errors.append(f"missing localization key {trait_key}")
                for epithet_id in member.epithets:
                    epithet_key = f"epithet.{epithet_id}.name"
                    if epithet_key not in localization:
                        errors.append(f"missing localization key {epithet_key}")
                for office_id in offices:
                    office_key = f"office.{office_id}"
                    if office_key not in localization:
                        errors.append(f"missing localization key {office_key}")

        parents = {member.id: (member.father, member.mother) for member in dynasty.members}
        for member in dynasty.members:
            _validate_parent_cycle(member.id, parents, dynasty_id=dynasty.id, errors=errors)

        if localization is not None:
            for suffix in ("name", "description"):
                key = f"gens.{dynasty.id}.{suffix}"
                if key not in localization:
                    errors.append(f"missing localization key {key}")

    if localization is not None:
        for trait in traits.traits:
            for suffix in ("name", "description"):
                key = f"trait.{trait.id}.{suffix}"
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


def validate_names(
    families: FamilyDocument,
    names: NamesDocument,
    *,
    localization: Mapping[str, str] | None = None,
) -> None:
    """Raise :class:`ContentError` if procedural name pools are unusable."""
    errors: list[str] = []
    gens_ids = {dynasty.id for dynasty in families.dynasties}
    for gens_id in sorted(gens_ids):
        if gens_id not in names.pools:
            errors.append(f"dynasty {gens_id}: missing procedural name pool")
    for gens_id in sorted(set(names.pools) - gens_ids):
        errors.append(f"name pool {gens_id!r}: unknown gens")
    if localization is not None:
        for gens_id, pool in sorted(names.pools.items()):
            for sex, entries in (("male", pool.male), ("female", pool.female)):
                for entry in entries:
                    key = f"name.{gens_id}.{sex}.{entry}"
                    if key not in localization:
                        errors.append(f"missing localization key {key}")
    if errors:
        raise ContentError(
            "name pool validation failed:\n" + "\n".join(f"- {error}" for error in errors)
        )


def validate_wave0_roster(families: FamilyDocument) -> None:
    """Raise :class:`ContentError` unless the canonical Wave 0 roster matches.

    ADR-0020 requires seven gentes with 35 characters: three playable men, one
    wife and one daughter per gens. Mechanics fixtures are validated by
    :func:`validate_dynasties` instead and may use a different tree shape.
    """
    errors: list[str] = []
    if len(families.dynasties) != 7:
        errors.append(f"expected 7 gentes, got {len(families.dynasties)}")
    total = sum(len(dynasty.members) for dynasty in families.dynasties)
    if total != 35:
        errors.append(f"expected 35 starting characters, got {total}")

    for dynasty in families.dynasties:
        where = f"dynasty {dynasty.id}"
        if dynasty.id.startswith("test_"):
            errors.append(f"{where}: test_* ids are forbidden in canonical content")
        counts = {"senator": 0, "equestrian": 0, "wife": 0, "daughter": 0, "child": 0}
        for member in dynasty.members:
            if member.id.startswith("test_"):
                errors.append(f"{where}: test_* character id {member.id!r} is forbidden")
            if member.status is not None:
                counts[member.status] += 1
            if not 2 <= len(member.traits) <= 3:
                errors.append(
                    f"{where}: character {member.id!r} must have 2-3 starting traits, "
                    f"got {len(member.traits)}"
                )
        if counts["senator"] + counts["equestrian"] != 3:
            errors.append(
                f"{where}: expected 3 playable men, got {counts['senator'] + counts['equestrian']}"
            )
        if counts["wife"] != 1:
            errors.append(f"{where}: expected exactly one wife, got {counts['wife']}")
        if counts["daughter"] != 1:
            errors.append(f"{where}: expected exactly one daughter, got {counts['daughter']}")
        if counts["child"] != 0:
            errors.append(f"{where}: child status is not allowed in the starting roster")

    if errors:
        raise ContentError(
            "wave 0 roster validation failed:\n" + "\n".join(f"- {error}" for error in errors)
        )


def province_by_id(document: MapDocument, province_id: str) -> ProvinceSpec:
    """Return a province or raise a content error."""
    for province in document.provinces:
        if province.id == province_id:
            return province
    raise ContentError(f"unknown province {province_id}")
