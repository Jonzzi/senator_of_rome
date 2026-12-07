"""Application composition root."""

from __future__ import annotations

from collections.abc import Sequence

from senator_of_rome.presentation.cli.main import main as cli_main


def main(argv: Sequence[str] | None = None) -> int:
    """Run Senator of Rome."""
    # TODO(ui): replace CLI dispatch with the Pygame composition root.
    return cli_main(argv)
