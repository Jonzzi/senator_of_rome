from __future__ import annotations

import argparse
from pathlib import Path

import pytest

from senator_of_rome import __version__
from senator_of_rome import app as app_module
from senator_of_rome.app import main as app_main


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        app_main(["--version"])

    assert exc_info.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_negative_seed_is_rejected() -> None:
    with pytest.raises(SystemExit) as exc_info:
        app_main(["--seed", "-1"])

    assert exc_info.value.code == 2


def test_dynasty_flags_are_forwarded_to_the_ui(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_run_ui(args: argparse.Namespace) -> int:
        captured["dynasty"] = args.dynasty
        captured["character"] = args.character
        captured["llm_config"] = args.llm_config
        return 0

    monkeypatch.setattr(app_module, "_run_ui", fake_run_ui)

    code = app_main(
        [
            "--dynasty",
            "test_gens_cornelia",
            "--character",
            "test_char_aulus",
        ]
    )

    assert code == 0
    assert captured == {
        "dynasty": "test_gens_cornelia",
        "character": "test_char_aulus",
        "llm_config": None,
    }


def test_llm_config_flag_is_forwarded_to_the_ui(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    captured: dict[str, object] = {}

    def fake_run_ui(args: argparse.Namespace) -> int:
        captured["llm_config"] = args.llm_config
        return 0

    monkeypatch.setattr(app_module, "_run_ui", fake_run_ui)
    config_path = tmp_path / "llm.yaml"

    code = app_main(["--llm-config", str(config_path)])

    assert code == 0
    assert captured["llm_config"] == config_path
