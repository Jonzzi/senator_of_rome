"""Static import-boundary checks for the hexagonal architecture."""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

import pytest

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src" / "senator_of_rome"

FORBIDDEN_IMPORTS: dict[str, tuple[str, ...]] = {
    "application": (
        "pygame",
        "senator_of_rome.content",
        "senator_of_rome.infrastructure",
        "senator_of_rome.presentation",
        "senator_of_rome.simlab",
    ),
    "domain": (
        "pygame",
        "senator_of_rome.application",
        "senator_of_rome.content",
        "senator_of_rome.infrastructure",
        "senator_of_rome.presentation",
        "senator_of_rome.simlab",
    ),
    "presentation": (
        "senator_of_rome.content",
        "senator_of_rome.infrastructure",
        "senator_of_rome.simlab",
    ),
}


def _python_files(layer: str) -> Iterator[Path]:
    yield from sorted((SOURCE_ROOT / layer).rglob("*.py"))


def _imports(path: Path) -> Iterator[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            yield node.module


def _matches(module: str, forbidden: str) -> bool:
    return module == forbidden or module.startswith(f"{forbidden}.")


@pytest.mark.parametrize("layer", sorted(FORBIDDEN_IMPORTS))
def test_layer_does_not_import_forbidden_modules(layer: str) -> None:
    violations: list[str] = []
    for path in _python_files(layer):
        for module in _imports(path):
            for forbidden in FORBIDDEN_IMPORTS[layer]:
                if _matches(module, forbidden):
                    violations.append(f"{path.relative_to(SOURCE_ROOT)} imports {module}")
    assert violations == []


def test_application_does_not_import_pygame() -> None:
    violations = [
        f"{path.relative_to(SOURCE_ROOT)} imports {module}"
        for path in _python_files("application")
        for module in _imports(path)
        if _matches(module, "pygame")
    ]
    assert violations == []
