from __future__ import annotations

from pathlib import Path

import pytest

from senator_of_rome.app import main as app_main
from senator_of_rome.simlab.main import main as simlab_main


def test_simlab_check_runs_a_save_load_roundtrip(
    content_root: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = simlab_main(
        [
            "check",
            "--content",
            str(content_root),
            "--seed",
            "7",
            "--save-dir",
            str(tmp_path),
        ]
    )

    assert code == 0
    output = capsys.readouterr().out
    assert "save/load: ok" in output
    assert "hash: sha256:" in output
    assert "61 provinces" in output
    assert (tmp_path / "quicksave.json").is_file()
    assert (tmp_path / "autosave_0.json").is_file()


def test_application_root_dispatches_headless_check(
    content_root: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = app_main(
        [
            "--check",
            "--content",
            str(content_root),
            "--seed",
            "7",
            "--save-dir",
            str(tmp_path),
        ]
    )

    assert code == 0
    assert "save/load: ok" in capsys.readouterr().out


def test_simlab_check_accepts_dynasty_and_character(
    content_root: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = simlab_main(
        [
            "check",
            "--content",
            str(content_root),
            "--seed",
            "7",
            "--dynasty",
            "test_gens_cornelia",
            "--character",
            "test_char_aulus",
            "--save-dir",
            str(tmp_path),
        ]
    )

    assert code == 0
    output = capsys.readouterr().out
    assert "player: test_gens_cornelia:test_char_aulus" in output
    assert "save/load: ok" in output


def test_simlab_reports_an_unknown_dynasty(
    content_root: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = simlab_main(
        [
            "check",
            "--content",
            str(content_root),
            "--dynasty",
            "missing_gens",
        ]
    )

    assert code == 2
    assert "selection error" in capsys.readouterr().out


def test_simlab_run_processes_a_requested_horizon(
    content_root: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = simlab_main(
        [
            "run",
            "--content",
            str(content_root),
            "--seed",
            "7",
            "--years",
            "1",
            "--policy",
            "idle",
            "--save-dir",
            str(tmp_path),
        ]
    )

    assert code == 0
    output = capsys.readouterr().out
    assert "commands: 24" in output
    assert "finished: no" in output
    assert "journal: 24 entries" in output
    assert "hash: sha256:" in output
    assert "save: quicksave.json (journal=24)" in output
    assert (tmp_path / "quicksave.json").is_file()


def test_simlab_dynasty_policy_reports_demography_metrics_and_is_deterministic(
    content_root: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    args = [
        "run",
        "--content",
        str(content_root),
        "--seed",
        "7",
        "--years",
        "1",
        "--policy",
        "dynasty",
        "--save-dir",
        str(tmp_path),
    ]

    code = simlab_main(args)

    assert code == 0
    output = capsys.readouterr().out
    assert "policy: dynasty, years: 1" in output
    assert "commands: 24" in output
    assert "finished: no" in output
    assert "dynasty: 2 gentes, 14 living, active_gens_living=7" in output
    assert "gens_extinct: no" in output
    assert "journal: 24 entries" in output
    assert "save: quicksave.json (journal=24)" in output
    assert (tmp_path / "quicksave.json").is_file()
    first_hash = next(line for line in output.splitlines() if line.startswith("hash: "))

    code = simlab_main(args)
    assert code == 0
    second_output = capsys.readouterr().out
    second_hash = next(line for line in second_output.splitlines() if line.startswith("hash: "))
    assert second_hash == first_hash
