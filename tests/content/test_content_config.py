from __future__ import annotations

from pathlib import Path

import pytest

from senator_of_rome.content.loader import (
    ContentError,
    load_balance,
    load_calendar,
    load_localization,
    load_manifest,
    load_map,
    load_scenario,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.content.schema import ScenarioMessageSpec
from senator_of_rome.content.validation import (
    validate_balance,
    validate_calendar,
    validate_information,
    validate_manifest,
    validate_map,
    validate_scenario,
)
from senator_of_rome.core.time import TICKS_PER_YEAR, CampaignCalendar
from senator_of_rome.domain.dynasty.life_stage import LifeStage


def test_manifest_pins_versions_and_lists_loaded_files(canonical_content_root: Path) -> None:
    manifest = load_manifest(canonical_content_root / "manifest.yaml")
    assert manifest.content_version == "0.2.0"
    assert manifest.schema_version == 6
    assert {
        "core/calendar.yaml",
        "core/balance.yaml",
        "core/map.yaml",
        "core/families.yaml",
        "core/names.yaml",
        "core/traits.yaml",
        "core/laws.yaml",
        "scenarios/start_300bc.yaml",
        "messages/core.yaml",
        "actions/core.yaml",
        "letters/core.yaml",
        "localization/ru.yaml",
    } <= set(manifest.files)
    validate_manifest(manifest, canonical_content_root)


def test_calendar_defines_the_400_year_horizon(content_root: Path) -> None:
    calendar = load_calendar(content_root / "core" / "calendar.yaml")
    assert calendar.start_year == -300
    assert calendar.year_count == 400
    assert calendar.ticks_per_year == TICKS_PER_YEAR
    assert len(calendar.months) == 12
    assert calendar.months[0].id == "ianuarius"
    validate_calendar(
        calendar,
        localization=load_localization(content_root / "localization" / "ru.yaml"),
    )

    campaign_calendar = CampaignCalendar(
        start_year=calendar.start_year,
        year_count=calendar.year_count,
    )
    assert campaign_calendar.total_ticks == 9600
    assert campaign_calendar.to_date(0).historical_year == -300
    assert campaign_calendar.to_date(campaign_calendar.last_tick).historical_year == 100


def test_balance_defines_turn_coefficients(content_root: Path) -> None:
    balance = load_balance(content_root / "core" / "balance.yaml")
    assert balance.turn.default_life_stage == "full"
    assert (balance.turn.ap.childhood, balance.turn.ap.cursus, balance.turn.ap.full) == (1, 2, 3)
    assert (
        balance.turn.span_ticks.childhood,
        balance.turn.span_ticks.cursus,
        balance.turn.span_ticks.full,
    ) == (24, 2, 1)
    validate_balance(balance)


def test_registry_exposes_application_contract(registry: ContentRegistry) -> None:
    assert registry.content_version == "0.1.0"
    assert registry.schema_version == 6

    calendar_info = registry.calendar_info
    assert calendar_info.calendar.total_ticks == 9600
    assert calendar_info.calendar.last_tick == 9599
    assert calendar_info.month_ids[0] == "ianuarius"
    assert len(calendar_info.month_ids) == 12

    rules = registry.turn_rules
    assert rules.default_life_stage is LifeStage.FULL
    assert rules.ap_for(LifeStage.FULL) == 3
    assert rules.span_for(LifeStage.CHILDHOOD) == 24
    assert rules.span_for(LifeStage.CURSUS) == 2
    assert rules.span_for(LifeStage.FULL) == 1
    assert rules.skip_personal_stress == 1

    scenario = registry.scenario_start()
    assert scenario.id == "start_300bc"
    assert scenario.start_tick == 0
    assert scenario.playable_power_id == "rome"
    assert len(scenario.controllers) == 61
    assert len(scenario.contested) == 7
    assert scenario.controllers["latium"] == "rome"
    assert scenario.messages == ()


def test_all_content_passes_cross_document_validation(
    content_root: Path,
    registry: ContentRegistry,
) -> None:
    validate_manifest(registry.manifest, content_root)
    validate_calendar(registry.calendar, localization=registry.localization)
    validate_balance(registry.balance)
    validate_map(registry.map, localization=registry.localization)
    validate_scenario(
        registry.scenario,
        registry.map,
        localization=registry.localization,
        calendar=registry.calendar_info.calendar,
        messages=registry.messages,
    )
    validate_information(
        registry.messages,
        registry.actions,
        registry.letters,
        balance=registry.balance,
        localization=registry.localization,
    )

    map_document = load_map(content_root / "core" / "map.yaml")
    scenario = load_scenario(content_root / "scenarios" / "start_300bc.yaml")
    assert len(map_document.provinces) == 61
    assert len(scenario.provinces) == 61


def test_calendar_rejects_a_scenario_tick_outside_the_horizon(
    registry: ContentRegistry,
) -> None:
    scenario = registry.scenario.model_copy(update={"start_tick": 9600})
    with pytest.raises(ContentError, match="outside the campaign calendar"):
        validate_scenario(
            scenario,
            registry.map,
            calendar=registry.calendar_info.calendar,
        )


def test_scenario_rejects_an_unknown_start_message(
    registry: ContentRegistry,
) -> None:
    scenario = registry.scenario.model_copy(
        update={"start_messages": (ScenarioMessageSpec(message="missing_message", delay_ticks=0),)}
    )
    with pytest.raises(ContentError, match="unknown message"):
        validate_scenario(
            scenario,
            registry.map,
            messages=registry.messages,
        )
