from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from senator_of_rome import app as app_module
from senator_of_rome.application.game_session import GameSession
from senator_of_rome.application.narrative_desk import MISCONFIGURED_NOTICE_KEY
from senator_of_rome.application.ports.narrative_tasks import NarrativeTaskOutcome
from senator_of_rome.application.views.narrative_view import NarrativeAvailability
from senator_of_rome.content.registry import ContentRegistry
from senator_of_rome.infrastructure.narrative import config as config_module
from senator_of_rome.infrastructure.narrative import worker as worker_module


class _CountingRunner:
    created = 0

    def __init__(self) -> None:
        type(self).created += 1
        self.cancelled = 0
        self.closed = 0

    def submit(self, **_: object) -> None:
        raise AssertionError("disabled or misconfigured narrative must not submit work")

    def poll(self) -> tuple[NarrativeTaskOutcome, ...]:
        return ()

    def cancel_pending(self) -> None:
        self.cancelled += 1

    def close(self) -> None:
        self.closed += 1


@pytest.fixture(autouse=True)
def _reset_runner_counter(monkeypatch: pytest.MonkeyPatch) -> None:
    _CountingRunner.created = 0
    monkeypatch.setattr(worker_module, "ThreadedNarrativeRunner", _CountingRunner)


def _write_config(path: Path, data: dict[str, object]) -> Path:
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path


def _session(registry: ContentRegistry) -> GameSession:
    return GameSession.new(registry, campaign_seed=7)


def test_explicit_missing_llm_config_degrades_with_notice(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    desk = app_module._build_narrative_desk(
        _session(registry),
        config_path=tmp_path / "missing.yaml",
    )

    status = desk.status()
    assert status.availability is NarrativeAvailability.MISCONFIGURED
    assert status.notice_key == MISCONFIGURED_NOTICE_KEY
    assert _CountingRunner.created == 0
    desk.close()


def test_invalid_llm_config_degrades_with_notice(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    path = tmp_path / "llm.yaml"
    path.write_text("enabled: [broken\n", encoding="utf-8")

    desk = app_module._build_narrative_desk(_session(registry), config_path=path)

    status = desk.status()
    assert status.availability is NarrativeAvailability.MISCONFIGURED
    assert status.notice_key == MISCONFIGURED_NOTICE_KEY
    assert _CountingRunner.created == 0
    desk.close()


def test_missing_default_config_silently_disables_narrative(
    tmp_path: Path,
    registry: ContentRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        config_module,
        "DEFAULT_LLM_CONFIG_PATH",
        tmp_path / "no-default.yaml",
    )

    desk = app_module._build_narrative_desk(_session(registry))

    status = desk.status()
    assert status.availability is NarrativeAvailability.DISABLED
    assert status.notice_key is None
    assert _CountingRunner.created == 0
    desk.close()


def test_invalid_existing_default_config_degrades_with_notice(
    tmp_path: Path,
    registry: ContentRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "default.yaml"
    path.write_text("format: 99\n", encoding="utf-8")
    monkeypatch.setattr(config_module, "DEFAULT_LLM_CONFIG_PATH", path)

    desk = app_module._build_narrative_desk(_session(registry))

    status = desk.status()
    assert status.availability is NarrativeAvailability.MISCONFIGURED
    assert status.notice_key == MISCONFIGURED_NOTICE_KEY
    assert _CountingRunner.created == 0
    desk.close()


def test_disabled_llm_config_creates_no_worker(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    path = _write_config(tmp_path / "llm.yaml", {"format": 1, "enabled": False})

    desk = app_module._build_narrative_desk(_session(registry), config_path=path)

    status = desk.status()
    assert status.availability is NarrativeAvailability.DISABLED
    assert status.notice_key is None
    assert _CountingRunner.created == 0
    desk.close()


def test_enabled_llm_config_creates_worker_and_can_close(
    tmp_path: Path,
    registry: ContentRegistry,
) -> None:
    path = _write_config(
        tmp_path / "llm.yaml",
        {
            "format": 1,
            "enabled": True,
            "cache": {"enabled": False},
        },
    )

    desk = app_module._build_narrative_desk(
        _session(registry),
        config_path=path,
        env={},
        cache_path=tmp_path / "narrative.json",
    )

    status = desk.status()
    assert status.availability is NarrativeAvailability.ENABLED
    assert status.notice_key is None
    assert _CountingRunner.created == 1
    desk.close()
