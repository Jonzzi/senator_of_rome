from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from senator_of_rome.application.ports.content import NamePool
from senator_of_rome.content.loader import ContentError, load_names
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.content.schema import DemographyBalanceSpec
from senator_of_rome.content.validation import validate_names
from senator_of_rome.domain.dynasty.rules import DemographyRules


def _registries(
    registry: ContentRegistry,
    canonical_registry: ContentRegistry,
) -> tuple[ContentRegistry, ContentRegistry]:
    return registry, canonical_registry


def test_manifest_lists_the_names_file_for_both_content_packs(
    registry: ContentRegistry,
    canonical_registry: ContentRegistry,
) -> None:
    assert "core/names.yaml" in registry.manifest.files
    assert "core/names.yaml" in canonical_registry.manifest.files


def test_validate_names_passes_for_canonical_and_fixture_content(
    registry: ContentRegistry,
    canonical_registry: ContentRegistry,
) -> None:
    for content in _registries(registry, canonical_registry):
        validate_names(
            content.families,
            content.names,
            localization=content.localization,
        )


def test_name_pools_cover_all_gentes_and_every_key_is_localized(
    registry: ContentRegistry,
    canonical_registry: ContentRegistry,
) -> None:
    for content in _registries(registry, canonical_registry):
        gens_ids = {dynasty.id for dynasty in content.families.dynasties}
        assert set(content.names.pools) == gens_ids
        for gens_id in sorted(gens_ids):
            pool = content.name_pool(gens_id)
            assert pool.gens_id == gens_id
            assert pool.male
            assert pool.female
            for sex, entries in (("male", pool.male), ("female", pool.female)):
                for index in range(len(entries)):
                    key = pool.key_for(sex, index)
                    assert key == f"name.{gens_id}.{sex}.{entries[index]}"
                    assert key in content.localization
                    assert content.localization[key]


def test_canonical_name_pools_cover_all_seven_gentes(
    canonical_registry: ContentRegistry,
) -> None:
    assert set(canonical_registry.names.pools) == {
        "gens_claudia",
        "gens_cornelia",
        "gens_fabia",
        "gens_valeria",
        "gens_aemilia",
        "gens_licinia",
        "gens_marcia",
    }
    assert canonical_registry.name_pool("gens_claudia").key_for("male", 0) == (
        "name.gens_claudia.male.appius"
    )
    assert canonical_registry.name_pool("gens_claudia").key_for("female", 0) == (
        "name.gens_claudia.female.prima"
    )
    with pytest.raises(KeyError):
        canonical_registry.name_pool("ghost_gens")


def test_name_pool_key_for_wraps_indices_and_selects_gender() -> None:
    pool = NamePool(
        gens_id="test_gens_pool",
        male=("alpha", "beta"),
        female=("gamma",),
    )

    assert pool.key_for("male", 0) == "name.test_gens_pool.male.alpha"
    assert pool.key_for("male", 1) == "name.test_gens_pool.male.beta"
    assert pool.key_for("male", 2) == "name.test_gens_pool.male.alpha"
    assert pool.key_for("female", 0) == "name.test_gens_pool.female.gamma"
    assert pool.key_for("female", 3) == "name.test_gens_pool.female.gamma"
    with pytest.raises(ValueError):
        NamePool(gens_id="test_gens_pool", male=(), female=("gamma",))
    with pytest.raises(ValueError):
        NamePool(gens_id="test_gens_pool", male=("Bad Entry",), female=("gamma",))
    with pytest.raises(ValueError):
        NamePool(gens_id="Bad-Gens", male=("alpha",), female=("gamma",))


def test_validate_names_reports_missing_pool(registry: ContentRegistry) -> None:
    names = registry.names.model_copy(
        update={
            "pools": {
                key: value
                for key, value in registry.names.pools.items()
                if key != "test_gens_cornelia"
            }
        }
    )

    with pytest.raises(
        ContentError,
        match=r"dynasty test_gens_cornelia: missing procedural name pool",
    ):
        validate_names(registry.families, names)


def test_validate_names_reports_unknown_pool(registry: ContentRegistry) -> None:
    pools = dict(registry.names.pools)
    pools["ghost_gens"] = registry.names.pools["test_gens_valeria"]
    names = registry.names.model_copy(update={"pools": pools})

    with pytest.raises(ContentError, match=r"name pool 'ghost_gens': unknown gens"):
        validate_names(registry.families, names)


def test_validate_names_reports_missing_localization_key(
    registry: ContentRegistry,
) -> None:
    valeria = registry.names.pools["test_gens_valeria"]
    pools = dict(registry.names.pools)
    pools["test_gens_valeria"] = valeria.model_copy(update={"male": (*valeria.male, "ghost")})
    names = registry.names.model_copy(update={"pools": pools})

    with pytest.raises(
        ContentError,
        match=r"missing localization key name\.test_gens_valeria\.male\.ghost",
    ):
        validate_names(
            registry.families,
            names,
            localization=registry.localization,
        )


def test_load_names_parses_pools_and_rejects_duplicates_and_empty_entries(
    tmp_path: Path,
) -> None:
    valid_path = tmp_path / "names_valid.yaml"
    valid_path.write_text(
        "format: 1\npools:\n  test_gens_a:\n    male: [alpha, beta]\n    female: [gamma]\n",
        encoding="utf-8",
    )
    loaded = load_names(valid_path)
    assert loaded.pools["test_gens_a"].male == ("alpha", "beta")
    assert loaded.pools["test_gens_a"].female == ("gamma",)

    duplicate_path = tmp_path / "names_duplicate.yaml"
    duplicate_path.write_text(
        "format: 1\npools:\n  test_gens_a:\n    male: [alpha, alpha]\n    female: [gamma]\n",
        encoding="utf-8",
    )
    with pytest.raises(ContentError, match="name pool entries must be unique"):
        load_names(duplicate_path)

    empty_path = tmp_path / "names_empty.yaml"
    empty_path.write_text(
        "format: 1\npools:\n  test_gens_a:\n    male: []\n    female: [gamma]\n",
        encoding="utf-8",
    )
    with pytest.raises(ContentError):
        load_names(empty_path)

    no_pools_path = tmp_path / "names_no_pools.yaml"
    no_pools_path.write_text("format: 1\npools: {}\n", encoding="utf-8")
    with pytest.raises(ContentError):
        load_names(no_pools_path)


def test_registry_dynasty_rules_demography_matches_balance_yaml(
    registry: ContentRegistry,
    canonical_registry: ContentRegistry,
) -> None:
    expected = DemographyRules(
        male_marriage_age=18,
        female_marriage_age=14,
        max_fertility_age=40,
        max_active_marriages_per_gens=3,
        marriage_chance_per_10000=6500,
        birth_chance_per_10000=2200,
        max_children_per_marriage=5,
        min_birth_spacing_years=2,
        male_birth_per_10000=5100,
        max_spouse_age_gap=15,
        external_bride_min_age=14,
        external_bride_max_age=30,
        trait_count_max=2,
    )

    for content in _registries(registry, canonical_registry):
        assert content.dynasty_rules.demography == expected
        spec = content.balance.dynasty.demography
        assert content.dynasty_rules.demography == DemographyRules(
            male_marriage_age=spec.male_marriage_age,
            female_marriage_age=spec.female_marriage_age,
            max_fertility_age=spec.max_fertility_age,
            max_active_marriages_per_gens=spec.max_active_marriages_per_gens,
            marriage_chance_per_10000=spec.marriage_chance_per_10000,
            birth_chance_per_10000=spec.birth_chance_per_10000,
            max_children_per_marriage=spec.max_children_per_marriage,
            min_birth_spacing_years=spec.min_birth_spacing_years,
            male_birth_per_10000=spec.male_birth_per_10000,
            max_spouse_age_gap=spec.max_spouse_age_gap,
            external_bride_min_age=spec.external_bride_min_age,
            external_bride_max_age=spec.external_bride_max_age,
            trait_count_max=spec.trait_count_max,
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"male_marriage_age": -1},
        {"max_active_marriages_per_gens": 0},
        {"marriage_chance_per_10000": 10_001},
        {"birth_chance_per_10000": 10_001},
        {"male_birth_per_10000": 10_001},
        {"max_children_per_marriage": 0},
        {"female_marriage_age": 20, "max_fertility_age": 19},
        {"external_bride_min_age": 31, "external_bride_max_age": 30},
        {"external_bride_min_age": 13},
    ],
)
def test_demography_balance_spec_rejects_out_of_range_values(
    canonical_registry: ContentRegistry,
    changes: dict[str, object],
) -> None:
    base = canonical_registry.balance.dynasty.demography.model_dump()
    data = {**base, **changes}

    with pytest.raises(ValidationError):
        DemographyBalanceSpec.model_validate(data)
