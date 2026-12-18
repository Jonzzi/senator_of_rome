"""Shared content loading and validation for composition roots."""

from __future__ import annotations

from pathlib import Path

from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.content.validation import (
    validate_balance,
    validate_calendar,
    validate_dynasties,
    validate_information,
    validate_manifest,
    validate_map,
    validate_names,
    validate_scenario,
)

DEFAULT_CONTENT_ROOT = Path(__file__).resolve().parents[3] / "content"


def resolve_content_root(value: Path | None) -> Path:
    """Resolve an explicit content directory or the repository default."""
    if value is not None:
        return value
    if DEFAULT_CONTENT_ROOT.is_dir():
        return DEFAULT_CONTENT_ROOT
    return Path.cwd() / "content"


def load_validated_registry(content_root: Path) -> ContentRegistry:
    """Load content and run the expensive cross-document checks."""
    registry = ContentRegistry.from_root(content_root)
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
    validate_dynasties(
        registry.families,
        registry.traits,
        registry.laws,
        start_year=registry.calendar.start_year,
        localization=registry.localization,
    )
    validate_names(
        registry.families,
        registry.names,
        localization=registry.localization,
    )
    return registry
