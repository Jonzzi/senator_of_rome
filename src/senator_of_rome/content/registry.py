"""Immutable content registry assembled at startup."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from senator_of_rome.content.loader import load_localization, load_map, load_scenario
from senator_of_rome.content.schema import MapDocument, ScenarioDocument


@dataclass(frozen=True, slots=True)
class ContentRegistry:
    """All static content needed for one session."""

    map: MapDocument
    scenario: ScenarioDocument
    localization: Mapping[str, str]

    @classmethod
    def from_root(
        cls,
        root: Path,
        *,
        language: str = "ru",
        scenario: str = "start_300bc",
    ) -> ContentRegistry:
        """Load content from a ``content/`` directory."""
        return cls(
            map=load_map(root / "core" / "map.yaml"),
            scenario=load_scenario(root / "scenarios" / f"{scenario}.yaml"),
            localization=load_localization(root / "localization" / f"{language}.yaml"),
        )

    def text(self, key: str) -> str:
        """Return a localized string or raise a clear error."""
        try:
            return self.localization[key]
        except KeyError as exc:
            raise KeyError(f"missing localization key: {key}") from exc
