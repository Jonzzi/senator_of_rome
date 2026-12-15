"""Shared test fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from senator_of_rome.content.registry import ContentRegistry

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTENT_ROOT = REPO_ROOT / "tests" / "fixtures" / "content"
CANONICAL_CONTENT_ROOT = REPO_ROOT / "content"


@pytest.fixture(scope="session")
def content_root() -> Path:
    """Test-fixture ``content/`` directory used by mechanics tests."""
    return CONTENT_ROOT


@pytest.fixture(scope="session")
def canonical_content_root() -> Path:
    """Repository ``content/`` directory with the canonical Wave 0 content."""
    return CANONICAL_CONTENT_ROOT


@pytest.fixture(scope="session")
def registry(content_root: Path) -> ContentRegistry:
    """Test content registry loaded once per test session."""
    return ContentRegistry.from_root(content_root)


@pytest.fixture(scope="session")
def canonical_registry(canonical_content_root: Path) -> ContentRegistry:
    """Canonical content registry loaded once per test session."""
    return ContentRegistry.from_root(canonical_content_root)
