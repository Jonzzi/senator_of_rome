"""Validate all static content and print a short report.

Usage::

    .\\.venv\\Scripts\\python.exe tools\\content_lint.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
for _path in (_REPO_ROOT / "src", _REPO_ROOT / "tools"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from senator_of_rome.content.loader import ContentError  # noqa: E402
from senator_of_rome.content.registry import ContentRegistry  # noqa: E402
from senator_of_rome.content.validation import (  # noqa: E402
    validate_balance,
    validate_calendar,
    validate_dynasties,
    validate_information,
    validate_manifest,
    validate_map,
    validate_names,
    validate_scenario,
    validate_wave0_information,
    validate_wave0_roster,
)


def main(argv: list[str] | None = None) -> int:
    """Run content lint and return a process exit code."""
    content_root = _REPO_ROOT / "content"
    if argv:
        content_root = Path(argv[0])
    try:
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
        validate_wave0_roster(registry.families)
        validate_wave0_information(
            registry.messages,
            registry.actions,
            registry.letters,
            localization=registry.localization,
        )
    except ContentError as exc:
        print(exc, file=sys.stderr)
        return 1

    calendar = registry.calendar_info.calendar
    print(
        "content ok: "
        f"version {registry.content_version}, schema {registry.schema_version}, "
        f"{len(registry.map.provinces)} provinces, "
        f"{len(registry.scenario.provinces)} scenario rows, "
        f"{calendar.total_ticks} ticks"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
