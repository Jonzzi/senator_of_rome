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
from senator_of_rome.content.validation import validate_map, validate_scenario  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Run content lint and return a process exit code."""
    content_root = _REPO_ROOT / "content"
    if argv:
        content_root = Path(argv[0])
    try:
        registry = ContentRegistry.from_root(content_root)
        validate_map(registry.map, localization=registry.localization)
        validate_scenario(registry.scenario, registry.map, localization=registry.localization)
    except ContentError as exc:
        print(f"content lint failed:\n{exc}", file=sys.stderr)
        return 1
    print(
        "content lint passed: "
        f"{len(registry.map.provinces)} provinces, "
        f"{len(registry.map.proconsulships)} proconsulships, "
        f"{len(registry.map.seas)} seas, "
        f"{len(registry.map.sea_routes)} sea routes, "
        f"{len(registry.scenario.powers)} powers"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
