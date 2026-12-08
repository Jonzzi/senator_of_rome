"""Shared test fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from senator_of_rome.content.registry import ContentRegistry

CONTENT_ROOT = Path(__file__).resolve().parents[1] / "content"


@pytest.fixture(scope="session")
def content_root() -> Path:
    """Repository ``content/`` directory."""
    return CONTENT_ROOT


@pytest.fixture(scope="session")
def registry(content_root: Path) -> ContentRegistry:
    """Full content registry loaded once per test session."""
    return ContentRegistry.from_root(content_root)
