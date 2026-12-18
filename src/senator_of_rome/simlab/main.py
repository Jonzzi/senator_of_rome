"""Headless campaign checks and full-horizon runs.

Usage::

    .\\.venv\\Scripts\\python.exe -m senator_of_rome.simlab check --seed 1
    .\\.venv\\Scripts\\python.exe -m senator_of_rome.simlab run --seed 42 --years 400
"""

from __future__ import annotations

import argparse
import tempfile
from collections.abc import Sequence
from pathlib import Path

from senator_of_rome.application.commands import EndTurn
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.ports.saves import (
    SaveBundle,
    SaveSlot,
    SaveSlotKind,
)
from senator_of_rome.content.bootstrap import load_validated_registry, resolve_content_root
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.core.serialization import state_hash
from senator_of_rome.core.time import TICKS_PER_YEAR
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository


def _repository(save_dir: Path, registry: ContentRegistry) -> JsonSaveRepository:
    return JsonSaveRepository(
        save_dir,
        content_version=registry.content_version,
        schema_version=registry.schema_version,
        calendar=registry.calendar_info.calendar,
    )


def _new_session(
    registry: ContentRegistry,
    seed: int,
    *,
    dynasty_id: str | None,
    character_id: str | None,
    saves: JsonSaveRepository | None = None,
) -> GameSession | None:
    """Create a session or report an invalid dynasty/character selection."""
    try:
        return GameSession.new(
            registry,
            campaign_seed=seed,
            dynasty_id=dynasty_id,
            character_id=character_id,
            saves=saves,
        )
    except (KeyError, ValueError) as exc:
        print(f"selection error: {exc}")
        return None


def _era(display_year: int, is_bc: bool) -> str:
    return f"{display_year} {'BC' if is_bc else 'AD'}"


def _check(
    content_root: Path,
    save_dir: Path,
    seed: int,
    dynasty_id: str | None,
    character_id: str | None,
) -> int:
    registry = load_validated_registry(content_root)
    calendar = registry.calendar_info.calendar
    repository = _repository(save_dir, registry)
    session = _new_session(
        registry,
        seed,
        dynasty_id=dynasty_id,
        character_id=character_id,
        saves=repository,
    )
    if session is None:
        return 2
    before_hash = session.state_hash()
    autosave_slot = session.autosave()
    session.quicksave()

    loaded = GameSession.load(
        registry,
        repository,
        SaveSlot(SaveSlotKind.QUICKSAVE),
    )
    after_hash = loaded.state_hash()
    latest = repository.load_latest_autosave()
    latest_hash = state_hash(latest.state)

    date = calendar.to_date(session.state.tick)
    first_date = calendar.to_date(0)
    last_date = calendar.to_date(calendar.last_tick)
    state = session.state
    view = session.player_view()

    print(f"content: {registry.content_version} (schema {registry.schema_version})")
    print(
        f"calendar: {_era(first_date.display_year, first_date.is_bc)} .. "
        f"{_era(last_date.display_year, last_date.is_bc)}, {calendar.total_ticks} ticks"
    )
    print(f"scenario: {state.meta.scenario_id}, {len(state.world.controllers)} provinces")
    print(f"campaign: {state.meta.campaign_id}")
    print(f"player: {state.dynasty.active_gens.id}:{state.dynasty.active_character_id}")
    print(
        f"state: tick={state.tick}, turn={state.turn.index}, phase={state.turn.phase.value}, "
        f"ap={state.turn.ap_remaining}/{state.turn.ap_total}"
    )
    print(
        f"date: {date.display_year} {'BC' if date.is_bc else 'AD'}, "
        f"month {date.month}, half {date.half + 1}"
    )
    print(f"map: {len(view.map.provinces)} provinces, {len(view.map.seas)} seas")
    print(f"journal: {len(loaded.journal)} entries")
    print(f"hash: {before_hash}")
    print(f"autosave: {autosave_slot.file_name}")
    if before_hash != after_hash or before_hash != latest_hash:
        print(f"save/load: FAILED (quick={after_hash}, latest={latest_hash})")
        return 1
    print("save/load: ok")
    return 0


def _run(
    content_root: Path,
    save_dir: Path | None,
    seed: int,
    years: int,
    policy: str,
    dynasty_id: str | None,
    character_id: str | None,
) -> int:
    if policy not in ("idle", "dynasty"):
        print(f"unsupported policy: {policy}")
        return 2
    if years < 1:
        print("years must be positive")
        return 2

    registry = load_validated_registry(content_root)
    calendar = registry.calendar_info.calendar
    session = _new_session(
        registry,
        seed,
        dynasty_id=dynasty_id,
        character_id=character_id,
    )
    if session is None:
        return 2
    start_tick = session.state.tick
    target_tick = min(calendar.total_ticks, start_tick + years * TICKS_PER_YEAR)

    commands = 0
    end_turn = EndTurn()
    while not session.state.endgame.is_finished and session.state.tick < target_tick:
        result = session.execute(end_turn)
        if not result.accepted:
            key = "unknown" if result.error is None else result.error.localization_key
            print(f"command rejected: {key}")
            return 1
        commands += 1

    state = session.state
    date = calendar.to_date(state.tick)
    finished_tick = state.endgame.finished_tick
    print(f"seed: {seed}")
    print(f"player: {state.dynasty.active_gens.id}:{state.dynasty.active_character_id}")
    print(f"policy: {policy}, years: {years}")
    print(f"commands: {commands}")
    print(
        f"state: tick={state.tick}, turn={state.turn.index}, phase={state.turn.phase.value}, "
        f"ap={state.turn.ap_remaining}/{state.turn.ap_total}"
    )
    print(
        f"date: {date.display_year} {'BC' if date.is_bc else 'AD'}, "
        f"month {date.month}, half {date.half + 1}"
    )
    print(
        f"finished: {'yes' if state.endgame.is_finished else 'no'}"
        + ("" if finished_tick is None else f" at tick {finished_tick}")
    )
    living = sum(1 for character in state.dynasty.characters.values() if character.alive)
    active_living = sum(
        1 for character in state.dynasty.living_members_of(state.dynasty.active_gens.id)
    )
    print(
        f"dynasty: {len(state.dynasty.gens)} gentes, {living} living, "
        f"active_gens_living={active_living}"
    )
    print(f"gens_extinct: {'yes' if state.endgame.is_extinct else 'no'}")
    print(f"journal: {len(session.journal)} entries")
    print(f"hash: {session.state_hash()}")

    if save_dir is not None:
        repository = _repository(save_dir, registry)
        slot = SaveSlot(SaveSlotKind.QUICKSAVE)
        repository.save(SaveBundle(state=state, journal=session.journal), slot)
        loaded = repository.load(slot)
        if state_hash(loaded.state) != session.state_hash():
            print("save/load: FAILED")
            return 1
        print(f"save: {slot.file_name} (journal={len(loaded.journal)})")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run a headless simlab command and return a process exit code."""
    parser = argparse.ArgumentParser(prog="senator-of-rome-simlab")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check_parser = subparsers.add_parser("check", help="validate content and a save/load roundtrip")
    check_parser.add_argument("--content", type=Path, default=None)
    check_parser.add_argument("--seed", type=int, default=1)
    check_parser.add_argument("--dynasty", default=None)
    check_parser.add_argument("--character", default=None)
    check_parser.add_argument("--save-dir", type=Path, default=None)

    run_parser = subparsers.add_parser("run", help="run the campaign headless")
    run_parser.add_argument("--content", type=Path, default=None)
    run_parser.add_argument("--seed", type=int, default=1)
    run_parser.add_argument("--years", type=int, default=400)
    run_parser.add_argument("--policy", choices=("idle", "dynasty"), default="idle")
    run_parser.add_argument("--dynasty", default=None)
    run_parser.add_argument("--character", default=None)
    run_parser.add_argument("--save-dir", type=Path, default=None)

    args = parser.parse_args(argv)

    if args.command == "check":
        content_root = resolve_content_root(args.content)
        seed = args.seed
        if save_dir := args.save_dir:
            return _check(
                content_root,
                save_dir,
                seed,
                args.dynasty,
                args.character,
            )
        with tempfile.TemporaryDirectory(prefix="senator_of_rome_check_") as temporary:
            return _check(
                content_root,
                Path(temporary),
                seed,
                args.dynasty,
                args.character,
            )

    if args.command == "run":
        content_root = resolve_content_root(args.content)
        return _run(
            content_root,
            args.save_dir,
            args.seed,
            args.years,
            args.policy,
            args.dynasty,
            args.character,
        )

    parser.error(f"unknown command: {args.command!r}")
    return 2
