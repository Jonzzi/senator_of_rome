"""Temporary command-line entry point."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from senator_of_rome import __version__


def main(argv: Sequence[str] | None = None) -> int:
    """Print the scaffold banner and exit."""
    parser = argparse.ArgumentParser(prog="senator-of-rome")
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.parse_args(argv)
    print(f"Senator of Rome {__version__}")
    # TODO(ui): replace the banner with the Pygame application.
    return 0
