"""Application composition root."""

from __future__ import annotations

import sys
from collections.abc import Sequence

from senator_of_rome.presentation.cli.main import main as cli_main


def main(argv: Sequence[str] | None = None) -> int:
    """Run Senator of Rome.

    ``check``/``--check`` runs the headless campaign check; everything else is
    the temporary CLI banner until the Pygame shell is implemented.
    """
    arguments = list(argv) if argv is not None else sys.argv[1:]
    if arguments and arguments[0] in {"check", "--check"}:
        # Lazy import keeps the normal CLI path free of persistence/content.
        from senator_of_rome.simlab.main import main as simlab_main

        return simlab_main(["check", *arguments[1:]])
    # TODO(ui): replace CLI dispatch with the Pygame composition root.
    return cli_main(arguments)
