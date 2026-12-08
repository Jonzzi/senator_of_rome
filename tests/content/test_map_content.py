from __future__ import annotations

from pathlib import Path

import pytest

from senator_of_rome.content.loader import (
    ContentError,
    load_localization,
    load_map,
    load_scenario,
)
from senator_of_rome.content.validation import validate_map, validate_scenario

CONTENT_ROOT = Path(__file__).resolve().parents[2] / "content"
MAP_PATH = CONTENT_ROOT / "core" / "map.yaml"
SCENARIO_PATH = CONTENT_ROOT / "scenarios" / "start_300bc.yaml"
LOCALIZATION_PATH = CONTENT_ROOT / "localization" / "ru.yaml"

CANONICAL_PROVINCES = {
    "latium",
    "etruria",
    "umbria",
    "picenum",
    "campania",
    "samnium",
    "apulia",
    "lucania",
    "bruttium",
    "liguria",
    "gallia_cispadana",
    "venetia_et_histria",
    "sicilia_orientalis",
    "sicilia_occidentalis",
    "sardinia",
    "corsica",
    "hispania_citerior",
    "baetica",
    "lusitania",
    "gallaecia",
    "celtiberia",
    "gallia_narbonensis",
    "aquitania",
    "celtica",
    "belgica",
    "armorica",
    "britannia",
    "caledonia",
    "germania_inferior",
    "germania_superior",
    "germania_magna",
    "pannonia",
    "noricum",
    "raetia",
    "dacia",
    "moesia",
    "sarmatia",
    "scythia",
    "illyria",
    "epirus",
    "macedonia",
    "achaia",
    "thracia",
    "asia",
    "bithynia_et_pontus",
    "galatia",
    "cappadocia",
    "cilicia",
    "lycia_et_pamphylia",
    "syria",
    "judaea",
    "arabia_petraea",
    "mesopotamia",
    "armenia",
    "africa_proconsularis",
    "numidia",
    "mauretania",
    "aegyptus",
    "libya",
    "cyprus",
    "creta",
}

EXPECTED_PROCONSULSHIPS = {
    "italia": 16,
    "hispania": 5,
    "gallia": 5,
    "britannia": 2,
    "germania": 3,
    "danuvius": 7,
    "graecia": 5,
    "oriens": 11,
    "africa": 4,
    "aegyptus": 3,
}


def test_map_has_all_canonical_entities() -> None:
    document = load_map(MAP_PATH)
    assert {province.id for province in document.provinces} == CANONICAL_PROVINCES
    assert len(document.provinces) == 61
    assert len(document.proconsulships) == 10
    assert len(document.seas) == 9
    assert len(document.sea_routes) == 22


def test_proconsulship_distribution_documents_danuvius_extension() -> None:
    document = load_map(MAP_PATH)
    counts = {row.id: 0 for row in document.proconsulships}
    for province in document.provinces:
        counts[province.proconsulship] += 1
    assert counts == EXPECTED_PROCONSULSHIPS


def test_edge_provinces_are_explicit() -> None:
    document = load_map(MAP_PATH)
    edge = {province.id for province in document.provinces if province.edge}
    assert edge == {"sarmatia", "scythia", "mesopotamia"}


def test_map_passes_cross_document_validation() -> None:
    document = load_map(MAP_PATH)
    localization = load_localization(LOCALIZATION_PATH)
    validate_map(document, localization=localization)


def test_every_map_entity_has_a_localized_name() -> None:
    document = load_map(MAP_PATH)
    localization = load_localization(LOCALIZATION_PATH)
    for province in document.provinces:
        assert localization[f"province.{province.id}.name"].strip()
    for proconsulship in document.proconsulships:
        assert localization[f"proconsulship.{proconsulship.id}.name"].strip()
    for sea in document.seas:
        assert localization[f"sea.{sea.id}.name"].strip()


def test_scenario_covers_the_whole_map() -> None:
    document = load_map(MAP_PATH)
    scenario = load_scenario(SCENARIO_PATH)
    localization = load_localization(LOCALIZATION_PATH)
    validate_scenario(scenario, document, localization=localization)
    assert len(scenario.powers) == 19
    assert [power.id for power in scenario.powers if power.playable] == ["rome"]
    assert {row.id for row in scenario.provinces} == CANONICAL_PROVINCES
    assert {row.controller for row in scenario.provinces} <= {
        power.id for power in scenario.powers
    } | {"independent"}


def test_loader_rejects_unknown_fields(tmp_path: Path) -> None:
    broken = tmp_path / "map.yaml"
    broken.write_text("format: 1\ngrid: {width: 10, height: 10}\nunknown: true\n", encoding="utf-8")
    with pytest.raises(ContentError):
        load_map(broken)


def test_loader_reports_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ContentError):
        load_map(tmp_path / "missing.yaml")
