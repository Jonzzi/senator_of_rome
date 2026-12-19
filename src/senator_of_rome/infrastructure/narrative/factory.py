"""Composition helpers for the optional narrative layer."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from senator_of_rome.application.narrative_service import NarrativeService
from senator_of_rome.application.ports.narrative import NarrativePort
from senator_of_rome.infrastructure.narrative.cache import build_narrative_cache
from senator_of_rome.infrastructure.narrative.config import (
    LlmConfig,
    api_key_is_missing,
    load_llm_config,
    resolve_api_key,
)
from senator_of_rome.infrastructure.narrative.llm_narrator import LlmNarrator
from senator_of_rome.infrastructure.narrative.openai_compat import OpenAiCompatibleClient
from senator_of_rome.infrastructure.narrative.template import (
    TemplateNarrator,
    UnavailableNarrator,
)


def build_narrative_service(
    *,
    config_path: Path | None = None,
    env: Mapping[str, str] | None = None,
    cache_path: Path | None = None,
    template: NarrativePort | None = None,
) -> NarrativeService:
    """Build the configured narrative service without touching the network."""
    config = load_llm_config(config_path)
    fallback = TemplateNarrator() if template is None else template
    if not config.enabled:
        return NarrativeService(primary=None, template=fallback)
    if api_key_is_missing(config, env=env):
        return NarrativeService(
            primary=UnavailableNarrator("missing_api_key"),
            template=fallback,
        )
    return NarrativeService(
        primary=_build_llm_narrator(config, env=env, cache_path=cache_path),
        template=fallback,
    )


def _build_llm_narrator(
    config: LlmConfig,
    *,
    env: Mapping[str, str] | None,
    cache_path: Path | None,
) -> LlmNarrator:
    client = OpenAiCompatibleClient(
        base_url=config.base_url,
        model=config.model,
        api_key=resolve_api_key(config, env=env),
        timeout=config.timeout,
        temperature=config.temperature,
        max_tokens=config.max_tokens,
        extra_body=config.extra_body,
    )
    cache = build_narrative_cache(
        enabled=config.cache.enabled,
        path=cache_path if cache_path is not None else config.cache.path,
        max_entries=config.cache.max_entries,
    )
    return LlmNarrator(config=config, client=client, cache=cache)
