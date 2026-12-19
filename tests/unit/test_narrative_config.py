from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from senator_of_rome.application.ports.narrative import (
    NarrativeRequest,
    NarrativeScene,
    NarrativeSource,
)
from senator_of_rome.infrastructure.narrative.config import (
    LlmConfig,
    LlmConfigError,
    load_llm_config,
    resolve_api_key,
)
from senator_of_rome.infrastructure.narrative.factory import build_narrative_service

REPO_CONFIG = Path(__file__).resolve().parents[2] / "config" / "llm.yaml"


def _write_config(path: Path, data: dict[str, object]) -> Path:
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path


def test_non_utf8_config_is_reported_as_config_error(tmp_path: Path) -> None:
    path = tmp_path / "llm.yaml"
    path.write_bytes(b"\xff\xfe\x00\x01")

    with pytest.raises(LlmConfigError, match="cannot read LLM config"):
        load_llm_config(path)


def test_repository_llm_config_is_valid_and_disabled_by_default() -> None:
    config = load_llm_config(REPO_CONFIG)

    assert config.enabled is False
    assert config.provider == "openai_compatible"
    assert config.base_url == "http://127.0.0.1:1337/v1"
    assert config.api_key_env is None
    assert config.cache.enabled is True
    assert config.extra_body == {"chat_template_kwargs": {"enable_thinking": False}}


def test_missing_or_malformed_config_fails_with_clear_error(tmp_path: Path) -> None:
    with pytest.raises(LlmConfigError, match="cannot read"):
        load_llm_config(tmp_path / "missing.yaml")

    invalid = _write_config(tmp_path / "invalid.yaml", {"format": 1, "enabled": "maybe"})
    with pytest.raises(LlmConfigError, match="invalid LLM config"):
        load_llm_config(invalid)


def test_config_rejects_unknown_fields_and_bad_urls(tmp_path: Path) -> None:
    unknown = _write_config(
        tmp_path / "unknown.yaml",
        {"format": 1, "enabled": False, "api_key": "secret"},
    )
    with pytest.raises(LlmConfigError, match="invalid LLM config"):
        load_llm_config(unknown)

    bad_url = _write_config(
        tmp_path / "bad_url.yaml",
        {"format": 1, "enabled": False, "base_url": "ftp://example.invalid"},
    )
    with pytest.raises(LlmConfigError, match="invalid LLM config"):
        load_llm_config(bad_url)


def test_config_extra_body_rejects_reserved_fields_and_non_json_values(
    tmp_path: Path,
) -> None:
    for key in ("model", "messages", "stream", "temperature", "max_tokens"):
        bad = _write_config(
            tmp_path / f"reserved_{key}.yaml",
            {"format": 1, "extra_body": {key: "override"}},
        )
        with pytest.raises(LlmConfigError, match="reserved request fields"):
            load_llm_config(bad)

    # A YAML date is parsed into datetime.date, which json.dumps cannot serialize.
    non_json = tmp_path / "non_json.yaml"
    non_json.write_text(
        "format: 1\nextra_body:\n  when: 2026-01-01\n",
        encoding="utf-8",
    )
    with pytest.raises(LlmConfigError, match="JSON-serializable"):
        load_llm_config(non_json)


def test_factory_forwards_extra_body_to_the_provider_client(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    class _CapturingClient:
        def __init__(self, **kwargs: object) -> None:
            captured.update(kwargs)

        def complete(self, messages: object) -> str:
            raise AssertionError("must not call the provider while building")

    monkeypatch.setattr(
        "senator_of_rome.infrastructure.narrative.factory.OpenAiCompatibleClient",
        _CapturingClient,
    )
    config_path = _write_config(
        tmp_path / "extra.yaml",
        {
            "format": 1,
            "enabled": True,
            "base_url": "http://127.0.0.1:1/v1",
            "model": "test-model",
            "extra_body": {"chat_template_kwargs": {"enable_thinking": False}},
            "cache": {"enabled": False},
        },
    )

    service = build_narrative_service(
        config_path=config_path,
        cache_path=tmp_path / "cache.json",
    )

    assert service.llm_enabled
    assert captured["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False}}


def test_api_key_is_resolved_only_from_the_named_environment_variable() -> None:
    config = LlmConfig(api_key_env="SENATOR_TEST_LLM_KEY")

    assert resolve_api_key(config, env={"SENATOR_TEST_LLM_KEY": " abc "}) == "abc"
    assert resolve_api_key(config, env={}) is None
    assert resolve_api_key(LlmConfig(), env={"SENATOR_TEST_LLM_KEY": "abc"}) is None


def test_disabled_config_creates_template_only_service(tmp_path: Path) -> None:
    config_path = _write_config(
        tmp_path / "disabled.yaml",
        {"format": 1, "enabled": False},
    )

    service = build_narrative_service(
        config_path=config_path,
        cache_path=tmp_path / "cache.json",
    )

    assert not service.llm_enabled


def test_missing_required_api_key_degrades_without_network(tmp_path: Path) -> None:
    config_path = _write_config(
        tmp_path / "missing_key.yaml",
        {
            "format": 1,
            "enabled": True,
            "base_url": "http://127.0.0.1:1/v1",
            "model": "test-model",
            "api_key_env": "SENATOR_TEST_MISSING_KEY",
            "cache": {"enabled": False},
        },
    )
    service = build_narrative_service(
        config_path=config_path,
        env={},
        cache_path=tmp_path / "cache.json",
    )
    request = NarrativeRequest(scene=NarrativeScene.LETTER, fallback_text="Шаблон.")

    result = service.narrate(request)

    assert service.llm_enabled
    assert result.source is NarrativeSource.TEMPLATE
    assert result.degraded
    assert result.error_code == "missing_api_key"
    assert result.response.text == "Шаблон."
