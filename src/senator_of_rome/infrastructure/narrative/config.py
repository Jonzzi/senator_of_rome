"""Loading and validating the optional LLM narrative configuration."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Final, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from senator_of_rome.infrastructure.narrative.openai_compat import RESERVED_REQUEST_FIELDS

DEFAULT_LLM_CONFIG_PATH: Final[Path] = Path("config") / "llm.yaml"
_ENV_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class LlmConfigError(RuntimeError):
    """Raised when ``config/llm.yaml`` cannot be read or validated."""


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class LlmCacheConfig(_StrictModel):
    """On-disk narrative cache settings, stored outside campaign saves."""

    enabled: bool = True
    path: Path | None = None
    max_entries: int = Field(default=256, ge=1, le=10_000)


class LlmCircuitBreakerConfig(_StrictModel):
    """Failure threshold and cooldown of the provider circuit breaker."""

    failure_threshold: int = Field(default=3, ge=1, le=20)
    cooldown_seconds: float = Field(default=60.0, gt=0, le=3600)


class LlmConfig(_StrictModel):
    """Validated contents of ``config/llm.yaml``."""

    format: Literal[1] = 1
    enabled: bool = False
    provider: Literal["openai_compatible"] = "openai_compatible"
    base_url: str = "http://127.0.0.1:1337/v1"
    model: str = "AtomicChat/gemma-4-E4B-it-Q4_K_M"
    api_key_env: str | None = None
    timeout: float = Field(default=20.0, gt=0, le=120)
    max_retries: int = Field(default=1, ge=0, le=3)
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_tokens: int = Field(default=320, ge=16, le=8192)
    extra_body: dict[str, object] = Field(default_factory=dict)
    circuit_breaker: LlmCircuitBreakerConfig = Field(default_factory=LlmCircuitBreakerConfig)
    cache: LlmCacheConfig = Field(default_factory=LlmCacheConfig)

    @field_validator("extra_body")
    @classmethod
    def _validate_extra_body(cls, value: dict[str, object]) -> dict[str, object]:
        reserved = sorted(set(value) & RESERVED_REQUEST_FIELDS)
        if reserved:
            raise ValueError(f"extra_body must not override reserved request fields: {reserved}")
        try:
            json.dumps(value, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"extra_body must be JSON-serializable: {exc}") from exc
        return dict(value)

    @field_validator("base_url")
    @classmethod
    def _validate_base_url(cls, value: str) -> str:
        stripped = value.strip().rstrip("/")
        if not stripped.startswith(("http://", "https://")):
            raise ValueError("base_url must start with http:// or https://")
        return stripped

    @field_validator("model")
    @classmethod
    def _validate_model(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("model must not be empty")
        return stripped

    @field_validator("api_key_env")
    @classmethod
    def _validate_api_key_env(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not _ENV_NAME.fullmatch(stripped):
            raise ValueError("api_key_env must be an environment variable name")
        return stripped


def load_llm_config(path: Path | None = None) -> LlmConfig:
    """Read and validate the LLM YAML config.

    Secrets are never stored in the file; ``api_key_env`` names an environment
    variable resolved separately by :func:`resolve_api_key`.
    """
    config_path = DEFAULT_LLM_CONFIG_PATH if path is None else Path(path)
    try:
        text = config_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise LlmConfigError(f"cannot read LLM config {config_path}: {exc}") from exc
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise LlmConfigError(f"invalid YAML in LLM config {config_path}: {exc}") from exc
    try:
        return LlmConfig.model_validate(data)
    except ValidationError as exc:
        raise LlmConfigError(f"invalid LLM config {config_path}:\n{exc}") from exc


def resolve_api_key(
    config: LlmConfig,
    *,
    env: Mapping[str, str] | None = None,
) -> str | None:
    """Resolve the optional provider API key from the environment."""
    if config.api_key_env is None:
        return None
    source = os.environ if env is None else env
    value = source.get(config.api_key_env)
    if value is None or not value.strip():
        return None
    return value.strip()


def api_key_is_missing(config: LlmConfig, *, env: Mapping[str, str] | None = None) -> bool:
    """Return whether the config requires a key that is absent from the env."""
    return config.api_key_env is not None and resolve_api_key(config, env=env) is None
