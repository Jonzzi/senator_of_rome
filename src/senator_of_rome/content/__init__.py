"""Static content schemas, loading and validation."""

from __future__ import annotations

from senator_of_rome.content.loader import (
    ContentError,
    load_localization,
    load_map,
    load_scenario,
)
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.content.schema import (
    GridSpec,
    LandEdgeSpec,
    MapDocument,
    PowerSpec,
    ProconsulshipSpec,
    ProvinceSpec,
    ScenarioDocument,
    ScenarioProvinceSpec,
    SeaRouteSpec,
    SeaSpec,
)
from senator_of_rome.content.validation import validate_map, validate_scenario

__all__ = [
    "ContentError",
    "ContentRegistry",
    "GridSpec",
    "LandEdgeSpec",
    "MapDocument",
    "PowerSpec",
    "ProconsulshipSpec",
    "ProvinceSpec",
    "ScenarioDocument",
    "ScenarioProvinceSpec",
    "SeaRouteSpec",
    "SeaSpec",
    "load_localization",
    "load_map",
    "load_scenario",
    "validate_map",
    "validate_scenario",
]
