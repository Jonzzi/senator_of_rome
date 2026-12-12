"""Application composition root."""

from __future__ import annotations

import argparse
import secrets
import sys
from collections.abc import Sequence
from pathlib import Path

from senator_of_rome import __version__
from senator_of_rome.content.loader import ContentError


def _generate_campaign_seed() -> int:
    """Return a fresh seed for a new campaign.

    This is composition-root code, not simulation logic. The seed is stored in
    ``CampaignMeta`` and every save, so a campaign remains fully reproducible.
    """
    return secrets.randbits(63)


def _run_ui(args: argparse.Namespace) -> int:
    # Lazy imports keep --version/--help and the headless check free of Pygame.
    from senator_of_rome.application.game_session import GameSession
    from senator_of_rome.content.bootstrap import (
        load_validated_registry,
        resolve_content_root,
    )
    from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository
    from senator_of_rome.infrastructure.persistence.paths import default_save_dir
    from senator_of_rome.presentation.pygame_ui.app import PygameApp

    content_root = resolve_content_root(args.content)
    registry = load_validated_registry(content_root)
    save_dir = args.save_dir if args.save_dir is not None else default_save_dir()
    repository = JsonSaveRepository(
        save_dir,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
    )
    seed = args.seed if args.seed is not None else _generate_campaign_seed()
    session = GameSession.new(
        registry,
        campaign_seed=seed,
        dynasty_id=args.dynasty,
        character_id=args.character,
        saves=repository,
    )
    application = PygameApp(
        session=session,
        text=registry,
        next_seed=seed,
        generate_seed=_generate_campaign_seed,
    )
    if args.dynasty is not None or args.character is not None:
        application.new_campaign(args.dynasty, args.character)
    return application.run()


def main(argv: Sequence[str] | None = None) -> int:
    """Run the game or a headless development command."""
    arguments = list(argv) if argv is not None else sys.argv[1:]
    if arguments and arguments[0] in {"check", "--check"}:
        from senator_of_rome.simlab.main import main as simlab_main

        return simlab_main(["check", *arguments[1:]])

    parser = argparse.ArgumentParser(prog="senator-of-rome")
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument("--content", type=Path, default=None, help="content directory")
    parser.add_argument("--save-dir", type=Path, default=None, help="save directory")
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="seed for the first campaign (default: random)",
    )
    parser.add_argument(
        "--dynasty",
        default=None,
        help="starting gens id (default: first authored gens)",
    )
    parser.add_argument(
        "--character",
        default=None,
        help="starting character id (default: gens start character)",
    )
    args = parser.parse_args(arguments)
    if args.seed is not None and args.seed < 0:
        parser.error("--seed must be non-negative")

    try:
        return _run_ui(args)
    except ContentError as exc:
        from senator_of_rome.presentation.pygame_ui.display import show_fatal_error

        message = f"Content failed to load. See the console for details.\n\n{exc}"
        show_fatal_error("Senator of Rome", message)
        return 1
    except (KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
