"""Narrative adapters: templates, OpenAI-compatible HTTP, cache and config."""

from senator_of_rome.application.narrative_service import (
    NarrativeResult,
    NarrativeService,
    build_letter_narrative_request,
)
from senator_of_rome.infrastructure.narrative.cache import (
    JsonNarrativeCache,
    MemoryNarrativeCache,
    NullNarrativeCache,
    build_narrative_cache,
    default_narrative_cache_path,
)
from senator_of_rome.infrastructure.narrative.config import (
    DEFAULT_LLM_CONFIG_PATH,
    LlmCacheConfig,
    LlmCircuitBreakerConfig,
    LlmConfig,
    LlmConfigError,
    load_llm_config,
    resolve_api_key,
)
from senator_of_rome.infrastructure.narrative.factory import build_narrative_service
from senator_of_rome.infrastructure.narrative.llm_narrator import LlmNarrator
from senator_of_rome.infrastructure.narrative.openai_compat import (
    ChatClient,
    ChatMessage,
    LlmProviderError,
    OpenAiCompatibleClient,
)
from senator_of_rome.infrastructure.narrative.schema import (
    NarrativeResponsePayload,
    parse_narrative_response,
)
from senator_of_rome.infrastructure.narrative.template import (
    TemplateNarrator,
    UnavailableNarrator,
)

__all__ = [
    "ChatClient",
    "ChatMessage",
    "DEFAULT_LLM_CONFIG_PATH",
    "JsonNarrativeCache",
    "LlmCacheConfig",
    "LlmCircuitBreakerConfig",
    "LlmConfig",
    "LlmConfigError",
    "LlmNarrator",
    "LlmProviderError",
    "MemoryNarrativeCache",
    "NarrativeResponsePayload",
    "NarrativeResult",
    "NarrativeService",
    "NullNarrativeCache",
    "OpenAiCompatibleClient",
    "TemplateNarrator",
    "UnavailableNarrator",
    "build_letter_narrative_request",
    "build_narrative_cache",
    "build_narrative_service",
    "default_narrative_cache_path",
    "load_llm_config",
    "parse_narrative_response",
    "resolve_api_key",
]
