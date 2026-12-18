"""Content loading with fast, path-aware failures."""

from __future__ import annotations

from pathlib import Path
from typing import Any, TypeVar

import yaml
from pydantic import BaseModel, ValidationError

from senator_of_rome.content.schema import (
    ActionDocument,
    BalanceDocument,
    CalendarDocument,
    FamilyDocument,
    LawDocument,
    LetterDocument,
    ManifestDocument,
    MapDocument,
    MessageDocument,
    NamesDocument,
    ScenarioDocument,
    TraitDocument,
)

ModelT = TypeVar("ModelT", bound=BaseModel)


class ContentError(RuntimeError):
    """Raised when content cannot be read or does not match its schema."""


def _read_yaml(path: Path) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ContentError(f"cannot read content file {path}: {exc}") from exc
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ContentError(f"invalid YAML in {path}: {exc}") from exc


def _validate_path(path: Path, model_type: type[ModelT], data: object) -> ModelT:
    try:
        return model_type.model_validate(data)
    except ValidationError as exc:
        raise ContentError(f"invalid content in {path}:\n{exc}") from exc


def load_map(path: Path) -> MapDocument:
    """Load and schema-validate ``map.yaml``."""
    return _validate_path(path, MapDocument, _read_yaml(path))


def load_scenario(path: Path) -> ScenarioDocument:
    """Load and schema-validate a scenario file."""
    return _validate_path(path, ScenarioDocument, _read_yaml(path))


def load_manifest(path: Path) -> ManifestDocument:
    """Load and schema-validate ``manifest.yaml``."""
    return _validate_path(path, ManifestDocument, _read_yaml(path))


def load_calendar(path: Path) -> CalendarDocument:
    """Load and schema-validate ``calendar.yaml``."""
    return _validate_path(path, CalendarDocument, _read_yaml(path))


def load_balance(path: Path) -> BalanceDocument:
    """Load and schema-validate ``balance.yaml``."""
    return _validate_path(path, BalanceDocument, _read_yaml(path))


def load_messages(path: Path) -> MessageDocument:
    """Load and schema-validate a message definitions file."""
    return _validate_path(path, MessageDocument, _read_yaml(path))


def load_actions(path: Path) -> ActionDocument:
    """Load and schema-validate an action definitions file."""
    return _validate_path(path, ActionDocument, _read_yaml(path))


def load_letters(path: Path) -> LetterDocument:
    """Load and schema-validate a letter topic definitions file."""
    return _validate_path(path, LetterDocument, _read_yaml(path))


def load_families(path: Path) -> FamilyDocument:
    """Load and schema-validate ``families.yaml``."""
    return _validate_path(path, FamilyDocument, _read_yaml(path))


def load_names(path: Path) -> NamesDocument:
    """Load and schema-validate ``names.yaml``."""
    return _validate_path(path, NamesDocument, _read_yaml(path))


def load_traits(path: Path) -> TraitDocument:
    """Load and schema-validate ``traits.yaml``."""
    return _validate_path(path, TraitDocument, _read_yaml(path))


def load_laws(path: Path) -> LawDocument:
    """Load and schema-validate ``laws.yaml``."""
    return _validate_path(path, LawDocument, _read_yaml(path))


def _flatten_localization(
    node: object,
    *,
    prefix: str,
    path: Path,
    result: dict[str, str],
) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if not isinstance(key, str) or not key:
                raise ContentError(f"invalid localization key in {path}: {key!r}")
            child = f"{prefix}.{key}" if prefix else key
            _flatten_localization(value, prefix=child, path=path, result=result)
        return
    if isinstance(node, str) and node:
        if prefix in result:
            raise ContentError(f"duplicate localization key {prefix} in {path}")
        result[prefix] = node
        return
    raise ContentError(
        f"localization value for {prefix or '<root>'} in {path} must be a non-empty string"
    )


def load_localization(path: Path) -> dict[str, str]:
    """Load a nested localization YAML as flat dotted keys."""
    data = _read_yaml(path)
    if not isinstance(data, dict):
        raise ContentError(f"localization root in {path} must be a mapping")
    result: dict[str, str] = {}
    _flatten_localization(data, prefix="", path=path, result=result)
    return result
